"""Frequency masking detection — Phase 2B.

Without stems we can't truly identify which element is masking which.
What we CAN do is detect critical-band patterns that indicate masking
risk: chronic energy buildup in mud regions, temporal lock between
sub-bass and low-mids (kick+bass stacking), and sustained energy in
vocal/lead presence zones (lead+vocal competition).

This module is the most heuristic-heavy in Phase 2B. Producers should
read findings as "potential issues worth checking" — false positives
around ~30% are expected. The frontend marks issues with severity, and
the LLM analyzer can frame them as suggestions rather than diagnoses.

Critical bands (Hz, label):
  20-100      sub + kick territory (kick-bass masking)
  100-300     low-mid mud (chord + bass + low harmonics)
  500-1000    boxy mid region (lead body + pad body)
  1000-3000   vocal / lead presence (vocals vs leads)
  5000-8000   air / cymbal region
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

import numpy as np

from audio_analysis.audio_loader import AudioFile


# ── Critical band catalog ──────────────────────────────────────────────────

@dataclass(frozen=True)
class _CriticalBand:
    name:          str             # e.g. "kick_bass"
    range_hz:      tuple[int, int]
    masked:        str             # what gets masked
    masking:       str             # what's masking
    suggestion:    str             # specific EQ fix


_CRITICAL_BANDS: list[_CriticalBand] = [
    _CriticalBand(
        name="kick_bass", range_hz=(60, 120),
        masked="kick attack",
        masking="bass note fundamental",
        suggestion=(
            "Side-chain compress bass against kick so bass ducks during the "
            "kick attack. Or notch -2 dB around the kick's fundamental on "
            "the bass bus."
        ),
    ),
    _CriticalBand(
        name="low_mid_mud", range_hz=(200, 400),
        masked="overall clarity",
        masking="chord stack + bass overtones",
        suggestion=(
            "Try a -2 to -4 dB wide cut around 250-300 Hz on the pad/chord "
            "bus. Mud here muddies everything above it."
        ),
    ),
    _CriticalBand(
        name="mid_box", range_hz=(500, 1000),
        masked="lead clarity",
        masking="pad body + vocal body",
        suggestion=(
            "Cut -1 to -3 dB around 700-900 Hz on chord stacks to make room "
            "for the lead. A narrow Q (1.5+) targets the boxiness."
        ),
    ),
    _CriticalBand(
        name="vocal_presence", range_hz=(1500, 3000),
        masked="vocal / lead intelligibility",
        masking="multiple competing leads",
        suggestion=(
            "Use dynamic EQ to scoop -2 dB at 2-3 kHz on supporting leads "
            "when the main vocal/lead is playing. Or pan supporting elements "
            "off-centre."
        ),
    ),
    _CriticalBand(
        name="air_clutter", range_hz=(5000, 8000),
        masked="cymbal definition",
        masking="lead presence + hi-hat energy",
        suggestion=(
            "Pull -1 dB around 6 kHz on the hi-hat bus, or shift the lead's "
            "presence peak slightly higher (4-5 kHz) to clear the air band."
        ),
    ),
]


# ── Result schema ──────────────────────────────────────────────────────────

@dataclass
class MaskingIssue:
    masked_element:        str
    masking_element:       str
    frequency_range_hz:    tuple[int, int]
    severity:              str            # 'minor' | 'moderate' | 'severe'
    suggestion:            str

    def to_dict(self) -> dict:
        return {
            "masked_element":     self.masked_element,
            "masking_element":    self.masking_element,
            "frequency_range_hz": list(self.frequency_range_hz),
            "severity":           self.severity,
            "suggestion":         self.suggestion,
        }


# ── STFT helpers ──────────────────────────────────────────────────────────

def _stft_energy_per_band(audio: AudioFile,
                            frame_size: int = 4096,
                            hop_size: int = 2048,
                            ) -> tuple[np.ndarray, dict[str, np.ndarray]]:
    """Compute per-frame energy in each critical band. Returns
    (frame_times_sec, {band_name: energy_per_frame_array})."""
    samples = audio.samples.astype(np.float64)
    sr      = audio.sample_rate
    n       = samples.shape[0]
    if n < frame_size:
        return np.array([]), {b.name: np.array([]) for b in _CRITICAL_BANDS}
    n_frames = max(1, (n - frame_size) // hop_size + 1)
    times    = np.arange(n_frames) * hop_size / sr

    window = np.hanning(frame_size)
    freqs  = np.fft.rfftfreq(frame_size, d=1.0 / sr)

    band_masks = {
        b.name: (freqs >= b.range_hz[0]) & (freqs < b.range_hz[1])
        for b in _CRITICAL_BANDS
    }

    energies = {b.name: np.zeros(n_frames) for b in _CRITICAL_BANDS}
    for i in range(n_frames):
        start = i * hop_size
        frame = samples[start:start + frame_size]
        if frame.shape[0] < frame_size:
            break
        spec  = np.abs(np.fft.rfft(frame * window))
        power = spec ** 2
        for b in _CRITICAL_BANDS:
            energies[b.name][i] = float(power[band_masks[b.name]].sum())
    return times, energies


def _to_db(energy: np.ndarray) -> np.ndarray:
    """Convert linear power to dB, with a small floor so log doesn't explode."""
    return 10.0 * np.log10(np.maximum(energy, 1e-12))


# ── Detection heuristics ───────────────────────────────────────────────────

def _detect_buildup(band: _CriticalBand,
                     energy_db: np.ndarray,
                     mean_db: float,
                     std_db: float,
                     ) -> Optional[MaskingIssue]:
    """A band where energy sits high AND varies little is a 'static
    buildup' — chronic masking risk."""
    if energy_db.size == 0:
        return None
    avg = float(np.mean(energy_db))
    var = float(np.std(energy_db))
    # Compare against the cross-band median + observed variation. If this
    # band's mean energy is >= 6 dB above the cross-band median AND its
    # variation is low (no transient activity), flag as buildup.
    if avg > mean_db + 6.0 and var < std_db + 2.0:
        severity = "severe" if avg > mean_db + 10.0 else "moderate"
        return MaskingIssue(
            masked_element=band.masked,
            masking_element=band.masking,
            frequency_range_hz=band.range_hz,
            severity=severity,
            suggestion=band.suggestion,
        )
    return None


def _detect_temporal_lock(band_a_db: np.ndarray, band_b_db: np.ndarray,
                            band_a: _CriticalBand, band_b: _CriticalBand,
                            ) -> Optional[MaskingIssue]:
    """Two bands moving in lockstep over time = the elements in them are
    walking together rhythmically. For kick+bass that's expected but
    when correlation is very high (~0.9+) it usually means the bass note
    has too much sub fundamental colliding with kick body."""
    if band_a_db.size < 10 or band_b_db.size < 10:
        return None
    if band_a_db.std() == 0 or band_b_db.std() == 0:
        return None
    corr = float(np.corrcoef(band_a_db, band_b_db)[0, 1])
    if corr < 0.85:
        return None
    severity = "severe" if corr > 0.95 else "moderate"
    return MaskingIssue(
        masked_element=f"{band_a.masked} / {band_b.masked}",
        masking_element=f"{band_a.masking} stacking with {band_b.masking}",
        frequency_range_hz=(band_a.range_hz[0], band_b.range_hz[1]),
        severity=severity,
        suggestion=(
            f"Tight temporal lock (corr={corr:.2f}) between "
            f"{band_a.range_hz[0]}-{band_a.range_hz[1]} Hz and "
            f"{band_b.range_hz[0]}-{band_b.range_hz[1]} Hz. "
            f"{band_a.suggestion}"
        ),
    )


# ── Public entry ──────────────────────────────────────────────────────────

def detect_masking(audio: AudioFile) -> list[MaskingIssue]:
    """Run the masking-suspect detector over the audio. Returns a list
    of MaskingIssue objects, sorted by severity (severe first)."""
    _, energies = _stft_energy_per_band(audio)
    if not energies or all(e.size == 0 for e in energies.values()):
        return []

    # Per-band dB-domain energies
    band_db: dict[str, np.ndarray] = {
        name: _to_db(arr) for name, arr in energies.items()
    }

    # Cross-band stats — used as a baseline to compare each band against
    all_means = [float(np.mean(arr)) for arr in band_db.values() if arr.size]
    all_stds  = [float(np.std(arr))  for arr in band_db.values() if arr.size]
    mean_db   = float(np.median(all_means)) if all_means else -100.0
    std_db    = float(np.median(all_stds))  if all_stds  else 1.0

    issues: list[MaskingIssue] = []
    band_lookup = {b.name: b for b in _CRITICAL_BANDS}

    # 1) Buildup detection per band
    for band in _CRITICAL_BANDS:
        issue = _detect_buildup(band, band_db[band.name], mean_db, std_db)
        if issue:
            issues.append(issue)

    # 2) Temporal-lock detection for kick_bass ↔ low_mid_mud
    if "kick_bass" in band_db and "low_mid_mud" in band_db:
        issue = _detect_temporal_lock(
            band_db["kick_bass"], band_db["low_mid_mud"],
            band_lookup["kick_bass"], band_lookup["low_mid_mud"],
        )
        if issue:
            issues.append(issue)

    # Sort by severity then by frequency range start
    severity_order = {"severe": 0, "moderate": 1, "minor": 2}
    issues.sort(key=lambda i: (severity_order.get(i.severity, 9),
                                  i.frequency_range_hz[0]))
    return issues


__all__ = ["MaskingIssue", "detect_masking"]
