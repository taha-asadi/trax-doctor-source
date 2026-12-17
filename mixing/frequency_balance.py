"""Frequency balance evaluator — Phase 2B.

Compares user's spectral profile (from audio_analysis.SpectralResult)
to the genre target band profile in genre_mix_targets. Each band is
classified as good / weak / boomy / muddy / harsh / dull / etc. based
on its dB delta to the genre target, with the overall tilt (dark /
balanced / bright) derived from the bass-vs-treble balance.

The module is purely interpretive — it doesn't touch audio. Inputs are
the spectral dict from AudioAnalyzer and a genre key.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from mixing.genre_mix_targets import (
    BAND_TOLERANCE_DB, BAND_TOLERANCE_DB_CRITICAL,
    get_band_profile, get_genre_mix_targets,
)


# Band-by-band classification vocabulary.
# Each entry: (label_when_high, label_when_low, label_when_in_range)
_BAND_LABELS: dict[str, tuple[str, str, str]] = {
    "bass":     ("boomy",  "weak",   "good"),
    "low_mid":  ("muddy",  "thin",   "good"),
    "mid":      ("boxy",   "scooped","good"),
    "high_mid": ("harsh",  "dull",   "good"),
    "treble":   ("sizzly", "dull",   "good"),
}


@dataclass
class FrequencyBalance:
    bass_balance:       str
    low_mid_balance:    str
    mid_balance:        str
    high_mid_balance:   str
    treble_balance:     str
    overall_tilt:       str        # 'balanced' | 'dark' | 'bright'
    target_curve_match: float       # 0-1
    band_deltas_db:     dict[str, float] = field(default_factory=dict)
    insights:           list[str]        = field(default_factory=list)
    suggestions:        list[str]        = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "bass_balance":       self.bass_balance,
            "low_mid_balance":    self.low_mid_balance,
            "mid_balance":        self.mid_balance,
            "high_mid_balance":   self.high_mid_balance,
            "treble_balance":     self.treble_balance,
            "overall_tilt":       self.overall_tilt,
            "target_curve_match": self.target_curve_match,
            "band_deltas_db":     dict(self.band_deltas_db),
            "insights":           list(self.insights),
            "suggestions":        list(self.suggestions),
        }


# ── Classification helpers ─────────────────────────────────────────────────

def _classify_band(delta_db: float, band: str) -> str:
    """Return the band's classification label given the dB delta to target."""
    high_label, low_label, good_label = _BAND_LABELS[band]
    if delta_db >= BAND_TOLERANCE_DB:
        return high_label
    if delta_db <= -BAND_TOLERANCE_DB:
        return low_label
    return good_label


def _overall_tilt(deltas: dict[str, float]) -> str:
    """Compute tilt from bass-vs-treble delta sum.
    Positive bass + negative treble → dark; reverse → bright."""
    bass_side  = deltas.get("bass", 0.0)    + 0.5 * deltas.get("low_mid", 0.0)
    treble_side = deltas.get("treble", 0.0) + 0.5 * deltas.get("high_mid", 0.0)
    diff = bass_side - treble_side
    if diff > 3.0:
        return "dark"
    if diff < -3.0:
        return "bright"
    return "balanced"


def _curve_match(deltas: dict[str, float]) -> float:
    """0-1 match score — 1.0 = exact match on every band; falls off
    linearly with average absolute deviation."""
    if not deltas:
        return 0.0
    avg_abs = sum(abs(v) for v in deltas.values()) / len(deltas)
    # 0 dB → 1.0; 10 dB avg deviation → 0.0
    return max(0.0, round(1.0 - avg_abs / 10.0, 3))


# ── Insight generators ────────────────────────────────────────────────────

def _band_insight(band: str, label: str, delta_db: float, genre: str) -> Optional[str]:
    """Plain-language insight for a single band, only when out of range."""
    if label == _BAND_LABELS[band][2]:           # 'good'
        return None
    direction = "above" if delta_db > 0 else "below"
    band_human = band.replace("_", "-")
    return (
        f"{band_human.title()} band is {label} — "
        f"{abs(delta_db):.1f} dB {direction} the {genre.replace('_', ' ')} target."
    )


def _band_suggestion(band: str, label: str, delta_db: float) -> Optional[str]:
    """Concrete EQ move suggestion. Returns None when band is on target."""
    if label == _BAND_LABELS[band][2]:
        return None
    # Use the magnitude of the deviation to scale the recommended cut/boost.
    cut_db = min(6.0, max(1.5, abs(delta_db) / 2.0))

    if band == "bass":
        if delta_db > 0:    # boomy
            return (
                f"Try a -{cut_db:.0f} dB shelf cut below 80 Hz, or use "
                f"side-chain compression on the bass bus triggered by kick."
            )
        return (
            f"Add ~+{cut_db:.0f} dB low-shelf at 60-80 Hz, or layer a sub-bass "
            f"sine wave to fill the bottom octave."
        )
    if band == "low_mid":
        if delta_db > 0:    # muddy
            return (
                f"Try a -{cut_db:.0f} dB cut around 250-400 Hz on pad bus or "
                f"chord bus. Watch for kick masking in the same region."
            )
        return (
            f"Add ~+{cut_db:.0f} dB at 200-300 Hz to fill body and warmth "
            f"on the bass and chord layers."
        )
    if band == "mid":
        if delta_db > 0:    # boxy
            return (
                f"Try a -{cut_db:.0f} dB narrow cut around 800 Hz-1 kHz on "
                f"the lead bus to remove honk."
            )
        return (
            f"Lift presence with +{cut_db:.0f} dB around 1 kHz on the lead or "
            f"vocal — careful not to add harshness above 2 kHz."
        )
    if band == "high_mid":
        if delta_db > 0:    # harsh
            return (
                f"Try a -{cut_db:.0f} dB cut around 3-5 kHz on the lead bus. "
                f"A wide low-Q bell works better than a narrow notch here."
            )
        return (
            f"Add +{cut_db:.0f} dB presence at 3-5 kHz on lead/vocal — this is "
            f"where definition and forward energy lives."
        )
    if band == "treble":
        if delta_db > 0:    # sizzly
            return (
                f"Try a -{cut_db:.0f} dB shelf cut above 10 kHz on the master "
                f"or on the cymbal/hat bus."
            )
        return (
            f"Lift air with +{cut_db:.0f} dB high-shelf at 10-14 kHz on the "
            f"master. Pair with a Pultec-style boost+cut for analog warmth."
        )
    return None


# ── Public entry ──────────────────────────────────────────────────────────

def analyze_frequency_balance(spectral: dict, genre: str) -> FrequencyBalance:
    """Build a FrequencyBalance from a SpectralResult dict and a genre.

    spectral is the dict form of audio_analysis.SpectralResult — it carries
    bass_energy_db / low_mid_energy_db / etc. (each normalized so the
    loudest band ≈ 0 dB).
    """
    profile = get_band_profile(genre)

    deltas: dict[str, float] = {}
    for band in ("bass", "low_mid", "mid", "high_mid", "treble"):
        user_db = float(spectral.get(f"{band}_energy_db", -100.0))
        target_db = profile.get(band, 0.0)
        deltas[band] = round(user_db - target_db, 2)

    labels = {band: _classify_band(deltas[band], band)
              for band in deltas}

    tilt    = _overall_tilt(deltas)
    match   = _curve_match(deltas)

    insights:    list[str] = []
    suggestions: list[str] = []
    # Critical bands first — bass, low_mid usually cause the worst-perceived
    # mix issues so we order suggestions by absolute deviation.
    band_order = sorted(deltas.keys(), key=lambda b: -abs(deltas[b]))
    for band in band_order:
        ins = _band_insight(band, labels[band], deltas[band], genre)
        if ins:
            insights.append(ins)
        sug = _band_suggestion(band, labels[band], deltas[band])
        if sug:
            suggestions.append(f"{band.replace('_', '-').title()}: {sug}")

    # Add overall-tilt insight when one side is materially off.
    if tilt != "balanced":
        if tilt == "dark":
            insights.append(
                f"Overall tonal balance is dark — bass and low-mids dominate "
                f"the spectrum. For {genre.replace('_', ' ')}, balanced curves "
                f"have stronger upper-mid presence."
            )
        else:
            insights.append(
                f"Overall tonal balance is bright — upper-mids and treble "
                f"dominate. For {genre.replace('_', ' ')}, balanced curves "
                f"have stronger bass weight."
            )

    return FrequencyBalance(
        bass_balance=labels["bass"],
        low_mid_balance=labels["low_mid"],
        mid_balance=labels["mid"],
        high_mid_balance=labels["high_mid"],
        treble_balance=labels["treble"],
        overall_tilt=tilt,
        target_curve_match=match,
        band_deltas_db=deltas,
        insights=insights,
        suggestions=suggestions,
    )


__all__ = ["FrequencyBalance", "analyze_frequency_balance"]
