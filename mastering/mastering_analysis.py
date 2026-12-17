"""MasteringAnalysis orchestrator — Phase 2C (ADR-023).

Builds the full MasteringReport by composing:
  - StreamingCompatibility   per-platform analysis (5 platforms)
  - TonalBalance             reference-curve comparison
  - MasterCharacter          descriptive character analysis
  - DeliveryRequirements     technical delivery validation
  - ChecklistItem list       producer-facing pre-master checklist
  - ActionableItem list      sorted by severity, the punch list

Inputs:
  audio_specific:  dict from AudioAnalyzer (lufs, true_peak, spectral, etc.)
  mix_report:      dict from MixAnalysis (frequency_balance, dynamic_range, …)
  audio_metadata:  dict from AudioAnalyzer (sample_rate, original_format, …)
  genre:           genre key

Output: MasteringReport with overall_master_readiness composite score.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Optional

from mastering.delivery_requirements    import (
    DeliveryRequirements, analyze_delivery_requirements,
)
from mastering.genre_master_targets     import get_genre_master_targets
from mastering.master_character         import (
    MasterCharacter, analyze_master_character,
)
from mastering.pre_master_checklist     import (
    ChecklistItem, build_pre_master_checklist,
)
from mastering.streaming_compatibility  import (
    StreamingCompatibility, analyze_streaming_compatibility,
)
from mastering.tonal_balance            import (
    TonalBalance, analyze_tonal_balance,
)


logger = logging.getLogger(__name__)


# ── ActionableItem ─────────────────────────────────────────────────────────

@dataclass
class ActionableItem:
    category:   str        # 'levels' | 'tonal' | 'character' | 'streaming' | 'delivery' | 'dynamics' | 'stereo' | 'technical'
    severity:   str        # 'minor' | 'moderate' | 'critical'
    issue:      str
    suggestion: str
    target_value: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "category":     self.category,
            "severity":     self.severity,
            "issue":        self.issue,
            "suggestion":   self.suggestion,
            "target_value": self.target_value,
        }


# ── MasteringReport ────────────────────────────────────────────────────────

@dataclass
class MasteringReport:
    overall_master_readiness: float
    genre:                    str
    streaming_compatibility:  StreamingCompatibility
    tonal_balance:            TonalBalance
    master_character:         MasterCharacter
    delivery_requirements:    DeliveryRequirements
    pre_master_checklist:     list[ChecklistItem]   = field(default_factory=list)
    actionable_items:         list[ActionableItem]  = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "overall_master_readiness": self.overall_master_readiness,
            "genre":                    self.genre,
            "streaming_compatibility":  self.streaming_compatibility.to_dict(),
            "tonal_balance":            self.tonal_balance.to_dict(),
            "master_character":         self.master_character.to_dict(),
            "delivery_requirements":    self.delivery_requirements.to_dict(),
            "pre_master_checklist":     [c.to_dict() for c in self.pre_master_checklist],
            "actionable_items":         [a.to_dict() for a in self.actionable_items],
        }


# ── Severity helpers ───────────────────────────────────────────────────────

def _status_to_severity(status: str) -> str:
    return {"critical": "critical", "warning": "moderate",
              "ready": "minor"}.get(status, "minor")


# ── Actionable-item builders ──────────────────────────────────────────────

def _items_from_streaming(sc: StreamingCompatibility) -> list[ActionableItem]:
    items: list[ActionableItem] = []
    # Promote the most-deviated platform to a critical item when it
    # would lose dynamics or has a > 4 LU mismatch.
    candidates = [
        sc.spotify_compatible, sc.apple_music_compatible,
        sc.youtube_compatible, sc.tidal_compatible, sc.soundcloud_compatible,
    ]
    for p in candidates:
        if abs(p.delta_lu) <= 2.0:
            continue
        sev = "critical" if abs(p.delta_lu) > 4.0 or p.will_lose_dynamics else "moderate"
        items.append(ActionableItem(
            category="streaming",
            severity=sev,
            issue=(
                f"{p.platform.replace('_', ' ').title()} compatibility: "
                f"master sits {p.delta_lu:+.1f} LU vs platform target "
                f"({p.target_lufs:.0f} LUFS)."
            ),
            suggestion=p.recommendation,
            target_value=f"target_lufs = {p.target_lufs:.0f}",
        ))
    return items


def _items_from_tonal(tb: TonalBalance) -> list[ActionableItem]:
    items: list[ActionableItem] = []
    if not tb.is_translation_friendly:
        items.append(ActionableItem(
            category="tonal",
            severity="moderate",
            issue=(
                f"Master may not translate well across playback systems "
                f"(translation score {tb.estimated_translation_score:.2f})."
            ),
            suggestion=tb.suggestions[0] if tb.suggestions
                          else "Reduce the band with the largest deviation from the pop reference curve.",
        ))
    # The largest genre-typical deviation
    genre_delta = tb.delta_from_genre_typical
    if genre_delta:
        worst = max(genre_delta.items(), key=lambda kv: abs(kv[1]))
        band, d = worst
        if abs(d) >= 3.0:
            items.append(ActionableItem(
                category="tonal",
                severity="moderate" if abs(d) < 6.0 else "critical",
                issue=(
                    f"Master deviates {d:+.1f} dB from the genre-typical curve "
                    f"in the {band} region."
                ),
                suggestion=tb.suggestions[0] if tb.suggestions
                              else f"Apply a wide EQ adjustment in {band} on the master.",
            ))
    return items


def _items_from_character(mc: MasterCharacter, genre: str) -> list[ActionableItem]:
    items: list[ActionableItem] = []
    if mc.estimated_genre_match < 0.5:
        items.append(ActionableItem(
            category="character",
            severity="moderate",
            issue=(
                f"Master character ({mc.descriptive_character}) doesn't match "
                f"typical {genre.replace('_', ' ')} delivery "
                f"(genre match {mc.estimated_genre_match:.2f})."
            ),
            suggestion=mc.suggestions[0] if mc.suggestions
                          else "Reference released tracks in the genre and adjust master bus toward their character.",
        ))
    if mc.transient_preservation < 0.4:
        items.append(ActionableItem(
            category="character",
            severity="moderate",
            issue=(
                f"Transient preservation is low ({mc.transient_preservation:.2f}). "
                f"Drums likely feel pushed back."
            ),
            suggestion=next((s for s in mc.suggestions if "transient" in s.lower() or "clipper" in s.lower()),
                              "Reduce master limiter pressure or insert a clipper to handle peaks."),
        ))
    return items


def _items_from_delivery(dr: DeliveryRequirements) -> list[ActionableItem]:
    items: list[ActionableItem] = []
    if not dr.sample_rate_ok:
        items.append(ActionableItem(
            category="delivery",
            severity="critical",
            issue=f"Sample rate {dr.sample_rate} Hz is below the 44.1 kHz streaming minimum.",
            suggestion="Re-bounce at 44.1 kHz or 48 kHz.",
            target_value="sample_rate ≥ 44100",
        ))
    if dr.bit_depth_ok is False:
        items.append(ActionableItem(
            category="delivery",
            severity="critical",
            issue=f"Bit depth {dr.bit_depth}-bit is below the 16-bit minimum.",
            suggestion="Re-bounce at 24-bit for mastering input or 16-bit for standard streaming.",
            target_value="bit_depth ≥ 16",
        ))
    if not dr.file_format_appropriate:
        items.append(ActionableItem(
            category="delivery",
            severity="critical",
            issue=f"File format {dr.file_format!r} not accepted for delivery.",
            suggestion="Bounce to .wav or .flac. Don't deliver mp3 as a master.",
            target_value="file_format ∈ {wav, flac}",
        ))
    for sug in dr.suggestions:
        if not any(a.suggestion == sug for a in items):
            items.append(ActionableItem(
                category="delivery", severity="moderate",
                issue="Delivery requirement not met.", suggestion=sug,
            ))
    return items


def _items_from_checklist(checklist: list[ChecklistItem]) -> list[ActionableItem]:
    """Hoist any 'critical' / 'warning' checklist items into actionable form."""
    items: list[ActionableItem] = []
    for c in checklist:
        if c.status == "ready":
            continue
        if not c.action_needed:
            continue
        items.append(ActionableItem(
            category=c.category,
            severity=_status_to_severity(c.status),
            issue=f"{c.requirement} — current: {c.current_state}.",
            suggestion=c.action_needed,
            target_value=c.requirement,
        ))
    return items


def _deduplicate(items: list[ActionableItem]) -> list[ActionableItem]:
    """Drop items with identical (category, issue) — checklist + per-module
    builders can sometimes emit the same finding twice."""
    seen: set[tuple[str, str]] = set()
    out: list[ActionableItem] = []
    for a in items:
        key = (a.category, a.issue[:80])
        if key in seen:
            continue
        seen.add(key)
        out.append(a)
    return out


# ── Composite readiness score ─────────────────────────────────────────────

def _overall_readiness(sc: StreamingCompatibility, tb: TonalBalance,
                          mc: MasterCharacter, dr: DeliveryRequirements,
                          checklist: list[ChecklistItem]) -> float:
    """Composite 0..1 master-readiness score.

    Weighting:
      30% — streaming compatibility (best-fit-platform delta)
      20% — tonal balance translation score
      20% — master character genre match
      15% — delivery requirements ready
      15% — checklist (no critical items)
    """
    # Streaming sub-score: based on best-fit platform delta (smaller = better)
    best_delta = min(abs(p.delta_lu) for p in (
        sc.spotify_compatible, sc.apple_music_compatible,
        sc.youtube_compatible, sc.tidal_compatible, sc.soundcloud_compatible,
    ))
    streaming_score = max(0.0, 1.0 - best_delta / 6.0)

    # Tonal sub-score
    tonal_score = tb.estimated_translation_score

    # Character sub-score
    char_score = mc.estimated_genre_match

    # Delivery sub-score — 1.0 if everything ok, 0.0 if any critical fail
    delivery_score = 1.0
    if not dr.sample_rate_ok:           delivery_score -= 0.5
    if not dr.file_format_appropriate:  delivery_score -= 0.5
    if dr.bit_depth_ok is False:        delivery_score -= 0.3
    delivery_score = max(0.0, delivery_score)

    # Checklist sub-score — fraction of items not 'critical'
    if checklist:
        criticals = sum(1 for c in checklist if c.status == "critical")
        warnings  = sum(1 for c in checklist if c.status == "warning")
        checklist_score = max(0.0, 1.0 - (criticals * 0.15) - (warnings * 0.05))
    else:
        checklist_score = 1.0

    composite = (
        0.30 * streaming_score +
        0.20 * tonal_score +
        0.20 * char_score +
        0.15 * delivery_score +
        0.15 * checklist_score
    )
    return round(max(0.0, min(1.0, composite)), 3)


# ── Public API ─────────────────────────────────────────────────────────────

class MasteringAnalysis:
    """Stateless. Construct once, call .analyze() per request."""

    def analyze(self,
                  audio_specific: dict,
                  mix_report:     dict,
                  audio_metadata: dict,
                  genre:          str,
                  ) -> MasteringReport:
        lufs   = float(audio_specific.get("lufs_integrated", -100.0))
        tp     = float(audio_specific.get("true_peak_dbtp",   0.0))

        sc = analyze_streaming_compatibility(lufs, tp)
        tb = analyze_tonal_balance(
            audio_specific.get("mix_balance", {}) or {},
            genre,
        )
        mc = analyze_master_character(audio_specific, mix_report, genre)
        dr = analyze_delivery_requirements(audio_metadata)

        checklist = build_pre_master_checklist(
            audio_specific=audio_specific,
            mix_report=mix_report,
            tonal_balance=tb.to_dict(),
            delivery=dr,
            genre=genre,
        )

        # Roll up actionable items from each subsystem + checklist
        items: list[ActionableItem] = []
        items.extend(_items_from_streaming(sc))
        items.extend(_items_from_tonal(tb))
        items.extend(_items_from_character(mc, genre))
        items.extend(_items_from_delivery(dr))
        items.extend(_items_from_checklist(checklist))
        items = _deduplicate(items)

        sev_order = {"critical": 0, "moderate": 1, "minor": 2}
        cat_order = {
            "levels": 0, "delivery": 1, "streaming": 2,
            "tonal": 3, "dynamics": 4, "character": 5,
            "stereo": 6, "technical": 7,
        }
        items.sort(key=lambda i: (sev_order.get(i.severity, 9),
                                     cat_order.get(i.category, 9)))

        readiness = _overall_readiness(sc, tb, mc, dr, checklist)

        return MasteringReport(
            overall_master_readiness=readiness,
            genre=genre,
            streaming_compatibility=sc,
            tonal_balance=tb,
            master_character=mc,
            delivery_requirements=dr,
            pre_master_checklist=checklist,
            actionable_items=items,
        )


__all__ = ["MasteringAnalysis", "MasteringReport", "ActionableItem"]
