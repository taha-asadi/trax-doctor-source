"""Master character — Phase 2C.

Descriptive analysis of the master's "feel": perceived loudness,
dynamic density, transient preservation, bass extension, high air.
Each metric is normalized 0..1. The combination drives a human-readable
character label like "punchy and loud" / "warm and dynamic" / "clean
and modern" / "dark and tight" / "spacious and dynamic" / etc.

Inputs are dict-form data from previous-phase analyses:
  - audio_specific.lufs_integrated         (loudness)
  - audio_specific.loudness_range_lu       (dynamic density)
  - mix_report.dynamic_range.crest_factor  (transient indicator)
  - mix_report.dynamic_range.drum_punch    (transient preservation)
  - mix_report.frequency_balance.band_deltas (bass extension, high air)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from mastering.genre_master_targets import get_genre_master_targets


@dataclass
class MasterCharacter:
    perceived_loudness:    float          # 0..1 — how loud the master reads
    dynamic_density:       float          # 0..1 — how compressed / how much the dynamic space is filled
    transient_preservation:float          # 0..1 — drum punch retained post-master
    bass_extension:        float          # 0..1 — how low the bass really goes
    high_air:              float          # 0..1 — >10 kHz presence
    estimated_genre_match: float          # 0..1 — matches the genre's typical character
    descriptive_character: str            # human-readable label
    insights:              list[str] = field(default_factory=list)
    suggestions:           list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "perceived_loudness":     self.perceived_loudness,
            "dynamic_density":        self.dynamic_density,
            "transient_preservation": self.transient_preservation,
            "bass_extension":         self.bass_extension,
            "high_air":               self.high_air,
            "estimated_genre_match":  self.estimated_genre_match,
            "descriptive_character":  self.descriptive_character,
            "insights":               list(self.insights),
            "suggestions":            list(self.suggestions),
        }


# ── Metric extraction ─────────────────────────────────────────────────────

def _perceived_loudness(lufs_integrated: float) -> float:
    """Map LUFS to 0..1. -22 LUFS → 0.0, -6 LUFS → 1.0 (typical mastering range)."""
    return max(0.0, min(1.0, (lufs_integrated + 22.0) / 16.0))


def _dynamic_density(loudness_range_lu: float) -> float:
    """Higher LR = more dynamic = lower density. Inverse mapping.
    1 LU → 1.0 (very dense / compressed); 16 LU → 0.0 (very dynamic)."""
    return max(0.0, min(1.0, (16.0 - loudness_range_lu) / 15.0))


def _transient_preservation(drum_punch: float, crest_db: float) -> float:
    """Combine drum_punch + crest factor into a 0..1 transient score.
    Drum punch is already 0..1; crest factor 6-12 dB is typical for
    preserved transients (above 12 = under-compressed, below 6 = smashed)."""
    crest_score = max(0.0, min(1.0, (crest_db - 4.0) / 8.0))
    return round((drum_punch * 0.6 + crest_score * 0.4), 3)


def _bass_extension(band_deltas_db: dict[str, float]) -> float:
    """Bass extension is good when bass band sits at or above target.
    band_deltas['bass'] is delta vs the genre band profile target.
    A delta of 0 dB → 0.7; +6 dB → 1.0; -6 dB → 0.3."""
    bass_delta = float(band_deltas_db.get("bass", 0.0))
    return max(0.0, min(1.0, 0.7 + bass_delta / 20.0))


def _high_air(band_deltas_db: dict[str, float]) -> float:
    """Treble band delta — higher = more 'air'."""
    treble_delta = float(band_deltas_db.get("treble", 0.0))
    return max(0.0, min(1.0, 0.5 + treble_delta / 16.0))


def _genre_match(perceived_loudness: float, dynamic_density: float,
                   transient_preservation: float, genre: str) -> float:
    """Score the master's character against the genre's expected character."""
    targets = get_genre_master_targets(genre) or {}
    target_lufs = float(targets.get("target_lufs_integrated", -10.0))
    target_lr   = float(targets.get("target_dynamic_range_lu", 6.0))
    transient_target = targets.get("transient_target", "preserved")

    # Loudness component
    target_loudness = _perceived_loudness(target_lufs)
    loudness_score = 1.0 - abs(perceived_loudness - target_loudness)

    # Density component
    target_density = _dynamic_density(target_lr)
    density_score = 1.0 - abs(dynamic_density - target_density)

    # Transient component
    transient_expectation = {
        "preserved": 0.7,
        "softened":  0.4,
        "smashed":   0.2,
    }.get(transient_target, 0.7)
    transient_score = 1.0 - abs(transient_preservation - transient_expectation)

    return round((loudness_score + density_score + transient_score) / 3.0, 3)


# ── Descriptive label synthesis ───────────────────────────────────────────

def _descriptive_character(perceived_loudness: float, dynamic_density: float,
                              transient_preservation: float, bass_extension: float,
                              high_air: float) -> str:
    """Combine the metrics into a short human-readable label."""
    # Loudness adjective
    if perceived_loudness >= 0.75:
        loud_adj = "loud"
    elif perceived_loudness >= 0.55:
        loud_adj = "balanced"
    elif perceived_loudness >= 0.35:
        loud_adj = "dynamic"
    else:
        loud_adj = "quiet"

    # Transient adjective
    if transient_preservation >= 0.65:
        trans_adj = "punchy"
    elif transient_preservation >= 0.40:
        trans_adj = "controlled"
    else:
        trans_adj = "smoothed"

    # Tonal adjective combining bass + air
    if bass_extension >= 0.65 and high_air >= 0.55:
        tonal_adj = "modern wide-spectrum"
    elif bass_extension >= 0.65 and high_air < 0.40:
        tonal_adj = "dark and bass-forward"
    elif bass_extension < 0.40 and high_air >= 0.55:
        tonal_adj = "bright and airy"
    elif bass_extension < 0.40 and high_air < 0.40:
        tonal_adj = "thin"
    else:
        tonal_adj = "even"

    return f"{trans_adj} and {loud_adj}, {tonal_adj}"


# ── Insight / suggestion synthesis ────────────────────────────────────────

def _build_insights(*, perceived_loudness: float, dynamic_density: float,
                      transient_preservation: float, bass_extension: float,
                      high_air: float, genre_match: float, genre: str,
                      ) -> tuple[list[str], list[str]]:
    insights:    list[str] = []
    suggestions: list[str] = []
    genre_human = genre.replace("_", " ")

    if genre_match >= 0.8:
        insights.append(
            f"Master character matches typical {genre_human} delivery "
            f"(score {genre_match:.2f})."
        )
    elif genre_match < 0.5:
        insights.append(
            f"Master character is materially different from typical "
            f"{genre_human} delivery (score {genre_match:.2f}). Decide "
            f"whether the deviation is intentional or a fix is needed."
        )

    if perceived_loudness < 0.4:
        insights.append("Perceived loudness is low for a release master.")
        suggestions.append(
            "Push the master limiter to land closer to the genre's "
            "target LUFS — under-loud masters lose impact even after "
            "platform normalization."
        )
    if dynamic_density >= 0.85:
        insights.append("Dynamic density is very high — the master may feel pumping or flat.")
        suggestions.append(
            "Back off bus compression by 1-2 dB and master limiter by "
            "0.5-1 dB. Aim for a loudness range of 5-7 LU for dance music."
        )
    if transient_preservation < 0.4:
        insights.append("Transient preservation is low — drums likely feel pushed back.")
        suggestions.append(
            "Reduce master limiter ceiling pressure, or use a clipper "
            "before the limiter to handle peaks without flattening transients."
        )
    if bass_extension < 0.4:
        insights.append("Bass extension is low — bottom octave feels thin on club systems.")
        suggestions.append(
            "Add a sub-bass layer or low-shelf boost at 50-80 Hz on the "
            "master. Reference on subwoofer-capable monitors."
        )
    if high_air < 0.4:
        insights.append("Top-end air is sparse — the master may feel dull on bright systems.")
        suggestions.append(
            "Add a gentle high-shelf at 10-14 kHz on the master, or use "
            "a tape/saturator plugin to generate harmonics in the top end."
        )
    if not insights:
        insights.append("Master character reads well across all measured dimensions.")
    return insights, suggestions


# ── Public entry ──────────────────────────────────────────────────────────

def analyze_master_character(audio_specific: dict, mix_report: dict,
                                genre: str) -> MasterCharacter:
    """Build a MasterCharacter from prior-phase analysis dicts."""
    lufs       = float(audio_specific.get("lufs_integrated", -22.0))
    lr         = float(audio_specific.get("loudness_range_lu", 0.0))
    dyn        = (mix_report.get("dynamic_range") or {})
    crest_db   = float(dyn.get("crest_factor", 6.0))
    drum_punch = float(dyn.get("drum_punch_score", 0.5))
    fb         = (mix_report.get("frequency_balance") or {})
    band_deltas = (fb.get("band_deltas_db") or {})

    perceived_loud  = _perceived_loudness(lufs)
    density         = _dynamic_density(lr)
    trans_pres      = _transient_preservation(drum_punch, crest_db)
    bass_ext        = _bass_extension(band_deltas)
    air             = _high_air(band_deltas)
    g_match         = _genre_match(perceived_loud, density, trans_pres, genre)

    label = _descriptive_character(perceived_loud, density, trans_pres,
                                       bass_ext, air)
    insights, suggestions = _build_insights(
        perceived_loudness=perceived_loud, dynamic_density=density,
        transient_preservation=trans_pres, bass_extension=bass_ext,
        high_air=air, genre_match=g_match, genre=genre,
    )

    return MasterCharacter(
        perceived_loudness=round(perceived_loud, 3),
        dynamic_density=round(density, 3),
        transient_preservation=round(trans_pres, 3),
        bass_extension=round(bass_ext, 3),
        high_air=round(air, 3),
        estimated_genre_match=g_match,
        descriptive_character=label,
        insights=insights,
        suggestions=suggestions,
    )


__all__ = ["MasterCharacter", "analyze_master_character"]
