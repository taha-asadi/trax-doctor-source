"""Spectral analysis — Phase 2A.3.

Frequency-band energy + mix-balance heuristics. Used to drive the
spectral feedback ("track is muddy / thin / harsh") and to feed the
production-pattern comparison in the user_patterns dict.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from audio_analysis.audio_loader import AudioFile


# Five-band split (Hz). Standard producer-facing band names.
_BANDS: dict[str, tuple[float, float]] = {
    "bass":     (20.0,   200.0),
    "low_mid":  (200.0,  500.0),
    "mid":      (500.0,  2000.0),
    "high_mid": (2000.0, 5000.0),
    "treble":   (5000.0, 20000.0),
}


@dataclass
class SpectralResult:
    spectral_centroid_mean: float
    spectral_centroid_std:  float
    spectral_rolloff_mean:  float
    bass_energy_db:         float
    low_mid_energy_db:      float
    mid_energy_db:          float
    high_mid_energy_db:     float
    treble_energy_db:       float
    is_muddy:               bool
    is_thin:                bool
    is_harsh:               bool

    def to_dict(self) -> dict:
        return self.__dict__.copy()


def _band_energies_db(audio: AudioFile) -> dict[str, float]:
    """Compute average energy per frequency band in dB. Uses a single
    Welch-style FFT split across the whole track for stability."""
    samples = audio.samples.astype(np.float64)
    n = samples.shape[0]
    if n == 0:
        return {b: -100.0 for b in _BANDS}

    # Hann-windowed full-length FFT (single-shot estimate is enough for
    # band-average energy; we're not doing per-frame analysis here).
    win = np.hanning(n)
    spectrum = np.fft.rfft(samples * win)
    freqs    = np.fft.rfftfreq(n, d=1.0 / audio.sample_rate)
    power    = np.abs(spectrum) ** 2

    out: dict[str, float] = {}
    for name, (lo, hi) in _BANDS.items():
        mask = (freqs >= lo) & (freqs < hi)
        band_power = power[mask].sum()
        if band_power <= 0:
            out[name] = -100.0
        else:
            out[name] = float(10.0 * np.log10(band_power))
    # Normalize: subtract the max so the loudest band reads ~0 dB.
    max_db = max(out.values())
    return {k: round(v - max_db, 2) for k, v in out.items()}


def _spectral_centroid_stats(audio: AudioFile, frame_size: int = 4096) -> tuple[float, float]:
    """Mean + std of the spectral centroid across frames. Centroid is the
    'brightness' indicator — higher = more high-frequency content."""
    samples = audio.samples.astype(np.float64)
    if samples.shape[0] < frame_size:
        return 0.0, 0.0
    hop = frame_size // 2
    centroids: list[float] = []
    for start in range(0, samples.shape[0] - frame_size, hop):
        frame = samples[start:start + frame_size] * np.hanning(frame_size)
        spectrum = np.abs(np.fft.rfft(frame))
        freqs    = np.fft.rfftfreq(frame_size, d=1.0 / audio.sample_rate)
        if spectrum.sum() <= 0:
            continue
        cen = float((freqs * spectrum).sum() / spectrum.sum())
        centroids.append(cen)
    if not centroids:
        return 0.0, 0.0
    return float(np.mean(centroids)), float(np.std(centroids))


def _spectral_rolloff(audio: AudioFile, rolloff_pct: float = 0.85,
                        frame_size: int = 4096) -> float:
    """Frequency below which `rolloff_pct` of the energy lies. Mean
    across frames."""
    samples = audio.samples.astype(np.float64)
    if samples.shape[0] < frame_size:
        return 0.0
    hop = frame_size // 2
    rolloffs: list[float] = []
    for start in range(0, samples.shape[0] - frame_size, hop):
        frame = samples[start:start + frame_size] * np.hanning(frame_size)
        spectrum = np.abs(np.fft.rfft(frame))
        freqs    = np.fft.rfftfreq(frame_size, d=1.0 / audio.sample_rate)
        total = spectrum.sum()
        if total <= 0:
            continue
        cum = np.cumsum(spectrum)
        idx = int(np.searchsorted(cum, total * rolloff_pct))
        idx = min(idx, len(freqs) - 1)
        rolloffs.append(float(freqs[idx]))
    if not rolloffs:
        return 0.0
    return float(np.mean(rolloffs))


def analyze_spectral(audio: AudioFile) -> SpectralResult:
    band_db = _band_energies_db(audio)
    cen_mean, cen_std = _spectral_centroid_stats(audio)
    rolloff = _spectral_rolloff(audio)

    # Mix-balance heuristics. Bands are normalized so the loudest is 0 dB.
    is_muddy = band_db["low_mid"] > -2.0 and band_db["low_mid"] > band_db["mid"]
    is_thin  = band_db["bass"] < -6.0
    is_harsh = band_db["high_mid"] > -2.0 and band_db["high_mid"] > band_db["mid"]

    return SpectralResult(
        spectral_centroid_mean=round(cen_mean, 1),
        spectral_centroid_std=round(cen_std, 1),
        spectral_rolloff_mean=round(rolloff, 1),
        bass_energy_db=band_db["bass"],
        low_mid_energy_db=band_db["low_mid"],
        mid_energy_db=band_db["mid"],
        high_mid_energy_db=band_db["high_mid"],
        treble_energy_db=band_db["treble"],
        is_muddy=bool(is_muddy),
        is_thin=bool(is_thin),
        is_harsh=bool(is_harsh),
    )


__all__ = ["SpectralResult", "analyze_spectral"]
