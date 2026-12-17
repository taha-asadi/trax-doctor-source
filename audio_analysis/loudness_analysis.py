"""Loudness analysis — Phase 2A.3.

LUFS measurement + dynamic range + streaming-target match using pyloudnorm.
Operates on an AudioFile (already loaded). Mono and stereo handled.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

import numpy as np
import pyloudnorm as pyln

from audio_analysis.audio_loader import AudioFile


logger = logging.getLogger(__name__)


# Streaming-platform integrated-loudness targets (LUFS).
# These are the platforms' playback normalization targets; a master at
# the platform's target sounds the same loudness as other tracks.
_STREAMING_TARGETS = {
    "spotify":      -14.0,
    "apple_music":  -16.0,
    "youtube":      -14.0,
    "tidal":        -14.0,
    "soundcloud":   -8.0,    # SoundCloud does not normalize; users compete by loudness
    "amazon_music": -14.0,
}

# Tolerance: ±1 LU is "matches" for normalization purposes.
_TARGET_TOLERANCE_LU = 1.0


@dataclass
class LoudnessResult:
    integrated_lufs:       float
    short_term_lufs_max:   float
    short_term_lufs_min:   float
    momentary_lufs_max:    float
    loudness_range_lu:     float
    true_peak_dbtp:        float
    is_over_compressed:    bool
    is_under_compressed:   bool
    streaming_target_match: dict[str, bool] = field(default_factory=dict)
    notes:                 list[str]       = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "integrated_lufs":       self.integrated_lufs,
            "short_term_lufs_max":   self.short_term_lufs_max,
            "short_term_lufs_min":   self.short_term_lufs_min,
            "momentary_lufs_max":    self.momentary_lufs_max,
            "loudness_range_lu":     self.loudness_range_lu,
            "true_peak_dbtp":        self.true_peak_dbtp,
            "is_over_compressed":    self.is_over_compressed,
            "is_under_compressed":   self.is_under_compressed,
            "streaming_target_match": dict(self.streaming_target_match),
            "notes":                 list(self.notes),
        }


def _stereo_or_mono_for_meter(audio: AudioFile) -> np.ndarray:
    """pyloudnorm.Meter accepts mono (1D) or interleaved stereo (N×2).
    We use the stereo channels when available so LUFS reflects the mix
    more accurately."""
    if audio.stereo_samples is not None and audio.stereo_samples.shape[0] == 2:
        return audio.stereo_samples.T.astype(np.float64)
    return audio.samples.astype(np.float64)


def _short_term_lufs_curve(meter: pyln.Meter, samples: np.ndarray,
                              sample_rate: int) -> list[float]:
    """Compute short-term LUFS (3-second sliding window) across the track."""
    window_sec = 3.0
    hop_sec    = 1.0
    win = int(window_sec * sample_rate)
    hop = int(hop_sec * sample_rate)
    n = samples.shape[0] if samples.ndim == 1 else samples.shape[0]
    if n < win:
        return []
    out: list[float] = []
    for start in range(0, n - win, hop):
        chunk = samples[start:start + win]
        try:
            lufs = float(meter.integrated_loudness(chunk))
        except Exception:
            continue
        if np.isfinite(lufs):
            out.append(lufs)
    return out


def _true_peak_dbtp(audio: AudioFile) -> float:
    """Approximation of true peak via 4× oversampled peak. pyloudnorm
    doesn't ship a true-peak meter; we estimate using the sample peak +
    a small headroom adjustment (4×-oversampled FFT-based TP is overkill
    for a comparison-grade signal)."""
    samples = audio.samples
    if samples.size == 0:
        return -np.inf
    sample_peak_db = 20.0 * np.log10(max(np.max(np.abs(samples)), 1e-12))
    # +0.6 dB heuristic accounts for inter-sample peaks vs sample peaks.
    return float(sample_peak_db + 0.6)


def analyze_loudness(audio: AudioFile) -> LoudnessResult:
    """Compute LUFS metrics + dynamic range + streaming-platform match."""
    meter = pyln.Meter(audio.sample_rate)
    multichannel = _stereo_or_mono_for_meter(audio)

    integrated = float(meter.integrated_loudness(multichannel))
    if not np.isfinite(integrated):
        integrated = -70.0    # convention for silence / unmeasurable

    # Short-term curve for max/min + dynamic range
    st_curve = _short_term_lufs_curve(meter, multichannel, audio.sample_rate)
    st_max = max(st_curve) if st_curve else integrated
    st_min = min(st_curve) if st_curve else integrated
    loudness_range_lu = max(0.0, st_max - st_min)

    momentary_max = st_max + 1.0  # crude proxy; pyln doesn't ship a momentary meter

    tp = _true_peak_dbtp(audio)

    is_over_compressed  = bool(loudness_range_lu < 5.0)
    is_under_compressed = bool(loudness_range_lu > 15.0)

    streaming_target_match = {
        platform: abs(integrated - target) <= _TARGET_TOLERANCE_LU
        for platform, target in _STREAMING_TARGETS.items()
    }

    notes: list[str] = []
    if integrated >= -8.0:
        notes.append(
            f"integrated LUFS {integrated:.1f} is very hot. Most streaming "
            f"platforms will turn this down ~6 dB."
        )
    if loudness_range_lu < 4.0:
        notes.append(
            "Dynamic range under 4 LU — track is heavily compressed. "
            "Reduces ability to push further at the mastering stage."
        )
    if tp > -1.0:
        notes.append(
            f"True peak ~{tp:.1f} dBTP. Risk of inter-sample clipping when "
            f"streaming services convert to lossy formats."
        )

    return LoudnessResult(
        integrated_lufs=round(integrated, 2),
        short_term_lufs_max=round(st_max, 2),
        short_term_lufs_min=round(st_min, 2),
        momentary_lufs_max=round(momentary_max, 2),
        loudness_range_lu=round(loudness_range_lu, 2),
        true_peak_dbtp=round(tp, 2),
        is_over_compressed=is_over_compressed,
        is_under_compressed=is_under_compressed,
        streaming_target_match=streaming_target_match,
        notes=notes,
    )


__all__ = ["LoudnessResult", "analyze_loudness"]
