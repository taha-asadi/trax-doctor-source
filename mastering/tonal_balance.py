"""Tonal balance — Phase 2C.

Compares the user's 6-band spectral profile to four reference master
curves (pop, electronic, acoustic, hip-hop) plus the detected genre's
expected curve. Identifies which "shape" the master most closely matches,
which is useful for producers who aren't sure their master tonally
matches their intended genre.

The 5-band data from audio_analysis.SpectralResult covers bass / low_mid /
mid / high_mid / treble. We map this onto the 6-band reference-curve
schema (20-100Hz / 100-300Hz / 300-1000Hz / 1000-3000Hz / 3000-10000Hz /
10000-20000Hz). Mapping is approximate — the 5-band SpectralResult is
the input we have, and the 6-band reference curves give finer-grained
target zones for tonal-shape interpretation.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from mastering.genre_master_targets import (
    REFERENCE_CURVES, get_genre_master_targets,
)


# Mapping from the 5-band SpectralResult to the 6-band reference-curve
# schema. low_mid covers both 100-300Hz and 300-1000Hz; mid covers
# 300-1000Hz and 1000-3000Hz; high_mid covers 1000-3000Hz and 3000-10000Hz.
# We split each 5-band value into two 6-band slots with the listed weight.
_BAND_MAPPING: dict[str, list[tuple[str, float]]] = {
    "bass":     [("20-100Hz", 1.0)],
    "low_mid":  [("100-300Hz", 0.6), ("300-1000Hz", 0.4)],
    "mid":      [("300-1000Hz", 0.6), ("1000-3000Hz", 0.4)],
    "high_mid": [("1000-3000Hz", 0.6), ("3000-10000Hz", 0.4)],
    "treble":   [("3000-10000Hz", 0.3), ("10000-20000Hz", 0.7)],
}


@dataclass
class TonalBalance:
    reference_curve:               str         # which standard the master most closely matches
    delta_from_pop_master:         dict[str, float]
    delta_from_electronic_master:  dict[str, float]
    delta_from_acoustic_master:    dict[str, float]
    delta_from_hip_hop_master:     dict[str, float]
    delta_from_genre_typical:      dict[str, float]
    is_translation_friendly:       bool
    estimated_translation_score:   float       # 0..1
    insights:                      list[str] = field(default_factory=list)
    suggestions:                   list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "reference_curve":              self.reference_curve,
            "delta_from_pop_master":        dict(self.delta_from_pop_master),
            "delta_from_electronic_master": dict(self.delta_from_electronic_master),
            "delta_from_acoustic_master":   dict(self.delta_from_acoustic_master),
            "delta_from_hip_hop_master":    dict(self.delta_from_hip_hop_master),
            "delta_from_genre_typical":     dict(self.delta_from_genre_typical),
            "is_translation_friendly":      self.is_translation_friendly,
            "estimated_translation_score":  self.estimated_translation_score,
            "insights":                     list(self.insights),
            "suggestions":                  list(self.suggestions),
        }


# ── 5-band → 6-band projection ────────────────────────────────────────────

def _project_to_six_band(spectral_5band: dict) -> dict[str, float]:
    """Map the 5-band SpectralResult dict to the 6-band reference schema.
    Each 5-band value contributes (weighted) to one or two 6-band slots."""
    out: dict[str, float] = {
        "20-100Hz": 0.0, "100-300Hz": 0.0, "300-1000Hz": 0.0,
        "1000-3000Hz": 0.0, "3000-10000Hz": 0.0, "10000-20000Hz": 0.0,
    }
    weights: dict[str, float] = {k: 0.0 for k in out}
    for src_band, mappings in _BAND_MAPPING.items():
        src_value = float(spectral_5band.get(f"{src_band}_energy_db", 0.0))
        for dest_band, weight in mappings:
            out[dest_band] += src_value * weight
            weights[dest_band] += weight
    # Normalize by accumulated weight
    return {k: round(v / max(weights[k], 1e-9), 2) for k, v in out.items()}


def _curve_delta(user_curve: dict[str, float],
                   target_curve: dict[str, float]) -> dict[str, float]:
    """Compute band-by-band dB delta. Positive = user higher than target."""
    return {
        band: round(user_curve.get(band, 0.0) - target_curve.get(band, 0.0), 2)
        for band in target_curve
    }


def _curve_match_score(delta: dict[str, float]) -> float:
    """Average absolute band delta → 0..1 match score.
    0 dB avg → 1.0; 10 dB avg → 0.0."""
    if not delta:
        return 0.0
    avg_abs = sum(abs(v) for v in delta.values()) / len(delta)
    return max(0.0, 1.0 - avg_abs / 10.0)


def _identify_best_match(user_curve: dict[str, float]) -> tuple[str, float]:
    """Walk REFERENCE_CURVES, return (curve_name, match_score) of the
    closest fit."""
    best_name, best_score = "", -1.0
    for name, curve in REFERENCE_CURVES.items():
        delta = _curve_delta(user_curve, curve)
        score = _curve_match_score(delta)
        if score > best_score:
            best_name, best_score = name, score
    return best_name, best_score


def _translation_friendly(user_curve: dict[str, float]) -> tuple[bool, float]:
    """A 'translation-friendly' master sits within ±4 dB of the pop_master
    curve in every band — that's the curve most likely to translate well
    across home / car / club / phone / earbud playback systems.
    Returns (is_friendly, estimated_translation_score)."""
    pop = REFERENCE_CURVES["pop_master"]
    delta = _curve_delta(user_curve, pop)
    max_dev = max(abs(v) for v in delta.values()) if delta else 0.0
    avg_dev = sum(abs(v) for v in delta.values()) / max(len(delta), 1)
    is_friendly = max_dev <= 4.0
    # Score: average deviation → friendly if low. 0 dB → 1.0, 8 dB → 0.0
    score = max(0.0, min(1.0, 1.0 - avg_dev / 8.0))
    return is_friendly, round(score, 3)


# ── Insight / suggestion synthesis ────────────────────────────────────────

def _insight_from_genre_delta(delta: dict[str, float],
                                 genre: str) -> Optional[str]:
    """Pick the largest deviation from the genre curve and turn it into
    a sentence the producer can act on."""
    if not delta:
        return None
    worst = max(delta.items(), key=lambda kv: abs(kv[1]))
    band, d = worst
    if abs(d) < 2.0:
        return f"Master tonal balance is well-matched to {genre.replace('_', ' ')} norms — no band is off by more than 2 dB."
    direction = "above" if d > 0 else "below"
    return (
        f"Worst genre-deviation band: {band} sits {abs(d):.1f} dB {direction} "
        f"the typical {genre.replace('_', ' ')} master curve."
    )


def _suggestion_from_genre_delta(delta: dict[str, float]) -> Optional[str]:
    """Pull the band with the largest deviation, suggest a concrete cut/boost."""
    if not delta:
        return None
    worst = max(delta.items(), key=lambda kv: abs(kv[1]))
    band, d = worst
    if abs(d) < 2.0:
        return None
    cut_db = min(4.0, max(1.0, abs(d) / 2.0))
    direction = "cut" if d > 0 else "boost"
    return (
        f"On the master, apply a wide ~±{cut_db:.0f} dB {direction} in the "
        f"{band} region to bring the curve closer to the genre's typical "
        f"shape. A linear-phase EQ is best at the master bus to avoid "
        f"phase smear."
    )


# ── Public entry ──────────────────────────────────────────────────────────

def analyze_tonal_balance(spectral_5band: dict, genre: str) -> TonalBalance:
    """Build a TonalBalance from the SpectralResult dict + detected genre."""
    user_curve = _project_to_six_band(spectral_5band)

    # Reference curves
    pop_delta       = _curve_delta(user_curve, REFERENCE_CURVES["pop_master"])
    electronic_delta = _curve_delta(user_curve, REFERENCE_CURVES["electronic_master"])
    acoustic_delta   = _curve_delta(user_curve, REFERENCE_CURVES["acoustic_master"])
    hip_hop_delta    = _curve_delta(user_curve, REFERENCE_CURVES["hip_hop_master"])

    # Genre-typical curve
    genre_targets = get_genre_master_targets(genre) or {}
    genre_curve   = genre_targets.get("spectral_signature", REFERENCE_CURVES["electronic_master"])
    genre_delta   = _curve_delta(user_curve, genre_curve)

    best_curve, _ = _identify_best_match(user_curve)
    is_friendly, friendliness_score = _translation_friendly(user_curve)

    insights:    list[str] = []
    suggestions: list[str] = []

    genre_ins = _insight_from_genre_delta(genre_delta, genre)
    if genre_ins:
        insights.append(genre_ins)
    insights.append(
        f"Closest reference-curve match: {best_curve.replace('_', ' ')}."
    )
    if is_friendly:
        insights.append(
            f"Master should translate well across playback systems "
            f"(score: {friendliness_score:.2f})."
        )
    else:
        insights.append(
            f"Translation across systems may be uneven "
            f"(score: {friendliness_score:.2f}) — the master deviates from "
            f"the pop reference curve in at least one band by more than 4 dB."
        )
    genre_sug = _suggestion_from_genre_delta(genre_delta)
    if genre_sug:
        suggestions.append(genre_sug)

    return TonalBalance(
        reference_curve=best_curve,
        delta_from_pop_master=pop_delta,
        delta_from_electronic_master=electronic_delta,
        delta_from_acoustic_master=acoustic_delta,
        delta_from_hip_hop_master=hip_hop_delta,
        delta_from_genre_typical=genre_delta,
        is_translation_friendly=is_friendly,
        estimated_translation_score=friendliness_score,
        insights=insights,
        suggestions=suggestions,
    )


__all__ = ["TonalBalance", "analyze_tonal_balance"]
