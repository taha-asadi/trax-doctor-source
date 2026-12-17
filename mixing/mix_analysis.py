"""MixAnalysis orchestrator — Phase 2B (ADR-022).

Combines the four interpretive modules (frequency balance, dynamics,
stereo field, headroom) plus optional masking detection (which needs
raw AudioFile access) into a single MixReport.

Inputs:
  audio_specific:  dict from AudioAnalyzer (loudness/spectral/stereo data)
  user_patterns:   dict from build_user_patterns_from_audio (or .als path)
  genre:           genre key for lookups in GENRE_MIX_TARGETS
  audio:           optional AudioFile — needed for masking detection +
                   per-band stereo width. When absent, those sections
                   degrade gracefully.

Output: MixReport with overall_mix_quality (0..1 composite), the five
sub-reports, a flat actionable_items list (the producer's punch list),
and a genre_match_score that summarizes how close the mix sits to the
genre's target profile.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field, asdict
from typing import Optional

from audio_analysis.audio_loader        import AudioFile
from mixing.dynamic_analysis            import (
    DynamicAnalysis, analyze_dynamics,
)
from mixing.frequency_balance           import (
    FrequencyBalance, analyze_frequency_balance,
)
from mixing.genre_mix_targets           import (
    LUFS_TOLERANCE_ON_TARGET, LUFS_TOLERANCE_MILD, get_genre_mix_targets,
)
from mixing.headroom_analysis           import (
    HeadroomAnalysis, analyze_headroom,
)
from mixing.masking_detection           import (
    MaskingIssue, detect_masking,
)
from mixing.stereo_field_analysis       import (
    StereoAnalysis, analyze_stereo_field,
)


logger = logging.getLogger(__name__)


# ── ActionableItem schema ──────────────────────────────────────────────────

@dataclass
class ActionableItem:
    category:                  str   # 'frequency' | 'dynamics' | 'stereo' | 'headroom' | 'masking'
    severity:                  str   # 'minor' | 'moderate' | 'critical'
    issue:                     str
    suggestion:                str
    target_value:              Optional[str] = None
    affected_frequency_range:  Optional[tuple[int, int]] = None

    def to_dict(self) -> dict:
        return {
            "category":                  self.category,
            "severity":                  self.severity,
            "issue":                     self.issue,
            "suggestion":                self.suggestion,
            "target_value":              self.target_value,
            "affected_frequency_range":  list(self.affected_frequency_range) if self.affected_frequency_range else None,
        }


# ── MixReport schema ───────────────────────────────────────────────────────

@dataclass
class MixReport:
    overall_mix_quality:  float
    genre:                str
    frequency_balance:    FrequencyBalance
    dynamic_range:        DynamicAnalysis
    stereo_field:         StereoAnalysis
    headroom:             HeadroomAnalysis
    masking_issues:       list[MaskingIssue]    = field(default_factory=list)
    actionable_items:     list[ActionableItem]  = field(default_factory=list)
    genre_match_score:    float                 = 0.0
    has_audio_samples:    bool                  = False

    def to_dict(self) -> dict:
        return {
            "overall_mix_quality": self.overall_mix_quality,
            "genre":               self.genre,
            "frequency_balance":   self.frequency_balance.to_dict(),
            "dynamic_range":       self.dynamic_range.to_dict(),
            "stereo_field":        self.stereo_field.to_dict(),
            "headroom":            self.headroom.to_dict(),
            "masking_issues":      [m.to_dict() for m in self.masking_issues],
            "actionable_items":    [a.to_dict() for a in self.actionable_items],
            "genre_match_score":   self.genre_match_score,
            "has_audio_samples":   self.has_audio_samples,
        }


# ── Severity classification helpers ───────────────────────────────────────

def _band_severity(delta_db: float) -> str:
    abs_d = abs(delta_db)
    if abs_d >= 6.0:
        return "critical"
    if abs_d >= 3.0:
        return "moderate"
    return "minor"


def _lufs_severity(delta_lufs: float) -> str:
    abs_d = abs(delta_lufs)
    if abs_d >= LUFS_TOLERANCE_MILD:
        return "critical"
    if abs_d >= LUFS_TOLERANCE_ON_TARGET:
        return "moderate"
    return "minor"


def _masking_severity(label: str) -> str:
    if label == "severe":   return "critical"
    if label == "moderate": return "moderate"
    return "minor"


# ── Actionable-item builders ──────────────────────────────────────────────

def _items_from_frequency(fb: FrequencyBalance) -> list[ActionableItem]:
    items: list[ActionableItem] = []
    for band, delta in fb.band_deltas_db.items():
        if abs(delta) < 3.0:
            continue
        # Match the suggestion that starts with this exact band name.
        # We use a "Band-Name:" prefix as the anchor so "Mid:" doesn't
        # match "High-Mid:" or "Low-Mid:".
        prefix = f"{band.replace('_', '-').title()}:"
        match = None
        for s in fb.suggestions:
            if s.startswith(prefix):
                match = s
                break
        suggestion = match or "Adjust EQ to bring this band closer to the genre target."
        items.append(ActionableItem(
            category="frequency",
            severity=_band_severity(delta),
            issue=(
                f"{band.replace('_', '-').title()} band sits "
                f"{delta:+.1f} dB from the genre target — "
                f"classified as {getattr(fb, f'{band}_balance')}."
            ),
            suggestion=suggestion,
            affected_frequency_range=_band_range_hz(band),
        ))
    return items


def _band_range_hz(band: str) -> Optional[tuple[int, int]]:
    return {
        "bass":     (20, 200),
        "low_mid":  (200, 500),
        "mid":      (500, 2000),
        "high_mid": (2000, 5000),
        "treble":   (5000, 20000),
    }.get(band)


def _items_from_dynamics(d: DynamicAnalysis, genre: str) -> list[ActionableItem]:
    items: list[ActionableItem] = []
    if d.is_over_compressed:
        items.append(ActionableItem(
            category="dynamics", severity="critical",
            issue=f"Loudness range {d.loudness_range_lu:.1f} LU — heavily compressed, dynamic interest crushed.",
            suggestion=(d.suggestions[0] if d.suggestions
                          else "Reduce mix-bus compression and/or master limiter."),
            target_value=f"loudness_range_lu ≥ 5 LU",
        ))
    if d.is_under_compressed:
        items.append(ActionableItem(
            category="dynamics", severity="moderate",
            issue=f"Loudness range {d.loudness_range_lu:.1f} LU — under-compressed for {genre.replace('_', ' ')}.",
            suggestion=(d.suggestions[0] if d.suggestions
                          else "Add bus compression and/or master limiter."),
            target_value=f"loudness_range_lu ≈ 5-7 LU",
        ))
    # Drum punch
    targets = get_genre_mix_targets(genre) or {}
    target_punch = float(targets.get("kick_punch_target", 0.65))
    if d.drum_punch_score < target_punch - 0.15:
        items.append(ActionableItem(
            category="dynamics", severity="moderate",
            issue=f"Drum punch score {d.drum_punch_score:.2f} — below the {genre.replace('_', ' ')} target ({target_punch:.2f}).",
            suggestion=(d.suggestions[-1] if d.suggestions
                          else "Add transient shaping to the kick bus."),
            target_value=f"drum_punch_score ≈ {target_punch:.2f}",
        ))
    return items


def _items_from_stereo(s: StereoAnalysis) -> list[ActionableItem]:
    items: list[ActionableItem] = []
    if s.is_bass_too_wide:
        items.append(ActionableItem(
            category="stereo", severity="moderate",
            issue=f"Bass stereo width {s.width_at_low:.2f} — wider than ideal for low-end mono power.",
            suggestion=s.suggestions[0] if s.suggestions
                          else "Apply a mono-maker plugin below the genre's bass-mono threshold.",
            target_value="width_at_low ≤ 0.30",
        ))
    if s.is_high_too_narrow:
        items.append(ActionableItem(
            category="stereo", severity="minor",
            issue=f"High-band stereo width {s.width_at_high:.2f} — narrower than typical, mix feels small.",
            suggestion=next((sug for sug in s.suggestions if "widen" in sug.lower()),
                            "Use a stereo widener on the cymbal / hat bus."),
            target_value="width_at_high ≥ 0.30",
        ))
    if s.phase_correlation < 0.3:
        items.append(ActionableItem(
            category="stereo", severity="critical",
            issue=f"Phase correlation {s.phase_correlation:.2f} — significant mono cancellation risk.",
            suggestion=(s.suggestions[-1] if s.suggestions
                          else "Check side energy in lows; mono-sum and listen for vanishing elements."),
            target_value="phase_correlation ≥ 0.3",
        ))
    return items


def _items_from_headroom(h: HeadroomAnalysis) -> list[ActionableItem]:
    items: list[ActionableItem] = []
    if h.clipping_detected:
        items.append(ActionableItem(
            category="headroom", severity="critical",
            issue=f"Clipping detected (samples at ±full scale).",
            suggestion=(h.suggestions[0] if h.suggestions
                          else "Reduce master gain by 3-6 dB and re-bounce."),
            target_value="peak_db ≤ -1 dBFS",
        ))
    elif h.peak_db > -3.0:
        items.append(ActionableItem(
            category="headroom", severity="moderate",
            issue=f"Pre-master peak {h.peak_db:.1f} dBFS — too hot for mastering input.",
            suggestion=(h.suggestions[0] if h.suggestions
                          else "Drop master gain so peaks sit near -6 dBFS."),
            target_value="peak_db ≈ -6 dBFS",
        ))
    elif h.peak_db < -12.0:
        items.append(ActionableItem(
            category="headroom", severity="minor",
            issue=f"Pre-master peak {h.peak_db:.1f} dBFS — very quiet.",
            suggestion="Verify mix-bus chain is engaged, or push master gain up.",
            target_value="peak_db ≈ -6 dBFS",
        ))
    if h.intersample_peaks_detected:
        items.append(ActionableItem(
            category="headroom", severity="moderate",
            issue="Intersample peaks above -1 dBTP detected.",
            suggestion=(next((s for s in h.suggestions if "true-peak" in s.lower()),
                            "Enable true-peak limiting on the master.")),
            target_value="true_peak_dbtp ≤ -1 dBTP",
        ))
    return items


def _items_from_masking(masking: list[MaskingIssue]) -> list[ActionableItem]:
    items: list[ActionableItem] = []
    for m in masking:
        items.append(ActionableItem(
            category="masking",
            severity=_masking_severity(m.severity),
            issue=(
                f"Suspected masking in {m.frequency_range_hz[0]}-"
                f"{m.frequency_range_hz[1]} Hz — {m.masked_element} "
                f"vs {m.masking_element}."
            ),
            suggestion=m.suggestion,
            affected_frequency_range=m.frequency_range_hz,
        ))
    return items


# ── LUFS check (uses audio_specific.lufs_integrated against genre target) ──

def _items_from_lufs(audio_specific: dict, genre: str) -> list[ActionableItem]:
    items: list[ActionableItem] = []
    if "lufs_integrated" not in audio_specific:
        return items
    integrated = float(audio_specific["lufs_integrated"])
    targets = get_genre_mix_targets(genre) or {}
    target_lufs = float(targets.get("target_lufs", -10.0))
    delta = integrated - target_lufs
    severity = _lufs_severity(delta)
    if severity == "minor":
        return items
    direction = "louder" if delta > 0 else "quieter"
    items.append(ActionableItem(
        category="headroom", severity=severity,
        issue=(
            f"Integrated LUFS {integrated:.1f} — {abs(delta):.1f} LU "
            f"{direction} than {genre.replace('_', ' ')} target ({target_lufs:.1f} LUFS)."
        ),
        suggestion=(
            f"Adjust master limiter / pre-master gain so the integrated "
            f"LUFS lands within ±2 LU of {target_lufs:.0f}. Streaming "
            f"platforms normalize, so under-loud tracks lose perceived "
            f"impact while over-loud tracks get turned down."
        ),
        target_value=f"target_lufs = {target_lufs:.0f}",
    ))
    return items


# ── Overall scoring ────────────────────────────────────────────────────────

def _overall_mix_quality(fb: FrequencyBalance, d: DynamicAnalysis,
                           s: StereoAnalysis, h: HeadroomAnalysis,
                           masking_count: int) -> float:
    """Weighted composite of subsystem signals. 0..1."""
    score = 0.0
    score += 0.35 * fb.target_curve_match
    # Dynamics — penalize over/under compression heavily.
    if d.is_over_compressed:
        score += 0.05
    elif d.is_under_compressed:
        score += 0.12
    else:
        score += 0.20
    # Stereo — full credit when nothing is flagged.
    stereo_score = 0.15
    if s.is_bass_too_wide:   stereo_score -= 0.05
    if s.is_high_too_narrow: stereo_score -= 0.03
    if s.phase_correlation < 0.3: stereo_score -= 0.07
    score += max(0.0, stereo_score)
    # Headroom — full credit when mastering-ready, partial when issues exist.
    if h.is_ready_for_mastering:
        score += 0.15
    else:
        score += 0.07
    # Masking — each issue subtracts.
    score += max(0.0, 0.15 - masking_count * 0.04)
    return round(max(0.0, min(1.0, score)), 3)


def _genre_match_score(fb: FrequencyBalance, d: DynamicAnalysis,
                         audio_specific: dict, genre: str) -> float:
    """How close the mix matches the genre's target profile. 0..1."""
    targets = get_genre_mix_targets(genre) or {}
    # Start from the frequency curve match
    score = 0.6 * fb.target_curve_match
    # LUFS proximity
    integrated = float(audio_specific.get("lufs_integrated", -100.0))
    target_lufs = float(targets.get("target_lufs", -10.0))
    lufs_delta = abs(integrated - target_lufs)
    lufs_score = max(0.0, 1.0 - lufs_delta / 6.0)
    score += 0.2 * lufs_score
    # Loudness range proximity
    target_lr = float(targets.get("target_loudness_range_lu", 6.0))
    lr_delta = abs(d.loudness_range_lu - target_lr)
    lr_score = max(0.0, 1.0 - lr_delta / 6.0)
    score += 0.2 * lr_score
    return round(max(0.0, min(1.0, score)), 3)


# ── Public API ─────────────────────────────────────────────────────────────

class MixAnalysis:
    """Stateless. Construct once, call .analyze() per request."""

    def analyze(self,
                  audio_specific: dict,
                  user_patterns:  dict,
                  genre: str,
                  *,
                  audio: Optional[AudioFile] = None,
                  ) -> MixReport:
        spectral = audio_specific.get("mix_balance", {}) or {}
        loudness = {
            "loudness_range_lu":   audio_specific.get("loudness_range_lu", 0.0),
            "is_over_compressed":  audio_specific.get(
                "streaming_compatibility", {}).get("over_compressed", False),
            "is_under_compressed": audio_specific.get(
                "streaming_compatibility", {}).get("under_compressed", False),
        }
        stereo_dict = audio_specific.get("stereo")

        # Frequency balance — pure interpretation of dict-form spectral.
        fb = analyze_frequency_balance(spectral, genre)

        # Dynamics + headroom + masking — need raw audio. When audio is
        # absent (e.g. .als path with no attached audio), substitute
        # stub values so we still emit a structurally consistent report.
        if audio is not None:
            dyn  = analyze_dynamics(audio, loudness, genre)
            head = analyze_headroom(audio, loudness)
            stereo_field = analyze_stereo_field(audio, stereo_dict, genre)
            masking = detect_masking(audio)
            has_audio = True
        else:
            dyn = DynamicAnalysis(
                crest_factor=0.0, loudness_range_lu=float(loudness["loudness_range_lu"]),
                is_over_compressed=loudness["is_over_compressed"],
                is_under_compressed=loudness["is_under_compressed"],
                drum_punch_score=0.0, sustained_vs_transient_ratio=0.0,
                insights=["Audio samples not attached — dynamic analysis limited."],
                suggestions=[],
            )
            head = HeadroomAnalysis(
                peak_db=0.0, rms_db=0.0, headroom_db=0.0,
                clipping_detected=False, intersample_peaks_detected=False,
                is_ready_for_mastering=False, suggested_pre_master_gain=0.0,
                insights=["Audio samples not attached — headroom analysis limited."],
                suggestions=[],
            )
            stereo_field = StereoAnalysis(
                width_at_low=0.0, width_at_mid=0.0, width_at_high=0.0,
                is_bass_too_wide=False, is_high_too_narrow=False,
                mono_compatibility=1.0, side_to_mid_ratio=0.0,
                phase_correlation=1.0,
                insights=["Audio samples not attached — per-band stereo field unavailable."],
                suggestions=[],
            )
            masking = []
            has_audio = False

        # Roll up actionable items
        items: list[ActionableItem] = []
        items.extend(_items_from_frequency(fb))
        items.extend(_items_from_dynamics(dyn, genre))
        items.extend(_items_from_stereo(stereo_field))
        items.extend(_items_from_headroom(head))
        items.extend(_items_from_lufs(audio_specific, genre))
        items.extend(_items_from_masking(masking))
        # Sort: critical first, then moderate, then minor; within severity,
        # frequency-related items first (they're typically the biggest wins).
        sev_order = {"critical": 0, "moderate": 1, "minor": 2}
        cat_order = {"frequency": 0, "headroom": 1, "dynamics": 2,
                       "masking": 3, "stereo": 4}
        items.sort(key=lambda i: (sev_order.get(i.severity, 9),
                                     cat_order.get(i.category, 9)))

        quality = _overall_mix_quality(fb, dyn, stereo_field, head, len(masking))
        genre_match = _genre_match_score(fb, dyn, audio_specific, genre)

        return MixReport(
            overall_mix_quality=quality,
            genre=genre,
            frequency_balance=fb,
            dynamic_range=dyn,
            stereo_field=stereo_field,
            headroom=head,
            masking_issues=masking,
            actionable_items=items,
            genre_match_score=genre_match,
            has_audio_samples=has_audio,
        )


__all__ = ["MixAnalysis", "MixReport", "ActionableItem"]
