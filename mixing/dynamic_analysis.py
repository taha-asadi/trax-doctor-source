"""Dynamic analysis — Phase 2B.

Crest factor, compression state, and rough transient/sustained ratio
inferred from the audio. Crest = peak-dB minus RMS-dB; mixes with low
crest factor are heavily limited; high crest = lots of dynamic
headroom remaining.

drum_punch_score is a rough estimate: ratio of transient peaks to RMS
in the kick/bass band (40-200 Hz). High score = punchy drum bus; low
score = muddy or over-compressed kick.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Optional

import numpy as np

from audio_analysis.audio_loader   import AudioFile
from mixing.genre_mix_targets      import (
    CREST_TOLERANCE_DB, LR_TOLERANCE_LU, get_genre_mix_targets,
)


@dataclass
class DynamicAnalysis:
    crest_factor:                  float
    loudness_range_lu:             float
    is_over_compressed:            bool
    is_under_compressed:           bool
    drum_punch_score:              float
    sustained_vs_transient_ratio:  float
    insights:                      list[str] = field(default_factory=list)
    suggestions:                   list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "crest_factor":                  self.crest_factor,
            "loudness_range_lu":             self.loudness_range_lu,
            "is_over_compressed":            self.is_over_compressed,
            "is_under_compressed":           self.is_under_compressed,
            "drum_punch_score":              self.drum_punch_score,
            "sustained_vs_transient_ratio":  self.sustained_vs_transient_ratio,
            "insights":                      list(self.insights),
            "suggestions":                   list(self.suggestions),
        }


# ── Helpers ────────────────────────────────────────────────────────────────

def _peak_db(samples: np.ndarray) -> float:
    if samples.size == 0:
        return -100.0
    peak = float(np.max(np.abs(samples)))
    return 20.0 * math.log10(max(peak, 1e-12))


def _rms_db(samples: np.ndarray) -> float:
    if samples.size == 0:
        return -100.0
    rms = float(np.sqrt(np.mean(np.square(samples.astype(np.float64)))))
    return 20.0 * math.log10(max(rms, 1e-12))


def _bandpass(samples: np.ndarray, sr: int, lo_hz: float, hi_hz: float) -> np.ndarray:
    """Quick FFT-domain bandpass. Returns time-domain filtered samples."""
    n = samples.shape[0]
    if n < 64:
        return np.zeros_like(samples)
    spectrum = np.fft.rfft(samples)
    freqs = np.fft.rfftfreq(n, d=1.0 / sr)
    mask = (freqs >= lo_hz) & (freqs <= hi_hz)
    spectrum = spectrum * mask
    return np.fft.irfft(spectrum, n=n)


def _drum_punch_score(audio: AudioFile) -> float:
    """Transient-peak vs RMS in 40-200 Hz band, normalized 0-1.

    Higher = more punch. We compute by:
      1. Bandpass to 40-200 Hz (where kick + sub-bass live).
      2. Take 20 ms peak envelope and 200 ms RMS envelope.
      3. Ratio of (peak max - rms max) in dB, normalized.
    """
    sr = audio.sample_rate
    band = _bandpass(audio.samples, sr, 40.0, 200.0)
    if band.size == 0 or np.max(np.abs(band)) <= 1e-9:
        return 0.0
    # Short peak envelope (20 ms windows)
    win = max(64, int(0.020 * sr))
    n_windows = band.shape[0] // win
    if n_windows < 4:
        return 0.0
    band = band[: n_windows * win].reshape(n_windows, win)
    peak_env = np.max(np.abs(band), axis=1)
    rms_env  = np.sqrt(np.mean(np.square(band), axis=1))
    peak_max = float(np.max(peak_env))
    rms_max  = float(np.max(rms_env))
    if rms_max <= 1e-9:
        return 0.0
    diff_db = 20.0 * math.log10(peak_max / rms_max)
    # 0 dB = no punch (sine-like); 12 dB+ = strong transient. Normalize.
    return max(0.0, min(1.0, diff_db / 12.0))


def _sustained_vs_transient_ratio(audio: AudioFile) -> float:
    """Ratio of 'sustained energy' to 'transient energy' across the track.

    Computed as the ratio of the 75th-percentile RMS (sustained presence)
    to the difference between peak and RMS envelopes (transient strength).
    Higher value = more sustained energy (pad / drone heavy tracks).
    """
    sr = audio.sample_rate
    samples = audio.samples
    win = max(128, int(0.040 * sr))    # 40 ms windows
    n_windows = samples.shape[0] // win
    if n_windows < 4:
        return 1.0
    frames = samples[: n_windows * win].reshape(n_windows, win)
    rms_env  = np.sqrt(np.mean(np.square(frames), axis=1))
    peak_env = np.max(np.abs(frames), axis=1)
    sustained = float(np.percentile(rms_env, 75)) + 1e-9
    transient = float(np.max(peak_env - rms_env)) + 1e-9
    return round(sustained / transient, 3)


# ── Insight + suggestion synthesis ────────────────────────────────────────

def _build_insights(*, crest: float, lr: float, punch: float,
                      target_crest: float, target_lr: float,
                      target_punch: float, genre: str,
                      is_over: bool, is_under: bool,
                      ) -> tuple[list[str], list[str]]:
    insights: list[str] = []
    suggestions: list[str] = []
    genre_human = genre.replace("_", " ")

    if is_over:
        insights.append(
            f"Loudness range is {lr:.1f} LU — heavily compressed "
            f"(under 5 LU). Track will lose dynamic interest."
        )
        suggestions.append(
            "Back off the master limiter by 1-2 dB or reduce mix-bus "
            "compressor ratio. Aim for loudness range of "
            f"~{target_lr:.1f} LU for {genre_human}."
        )
    if is_under:
        insights.append(
            f"Loudness range is {lr:.1f} LU — under-compressed for "
            f"{genre_human} (target ~{target_lr:.1f} LU). The mix will "
            f"feel quiet next to released tracks."
        )
        suggestions.append(
            "Add 2-4 dB of bus compression with slow attack / fast release "
            "on the master, or run a limiter at -1 dB gain reduction."
        )
    elif not is_over:
        crest_delta = crest - target_crest
        if abs(crest_delta) > CREST_TOLERANCE_DB:
            direction = "high" if crest_delta > 0 else "low"
            insights.append(
                f"Crest factor is {crest:.1f} dB ({direction} for "
                f"{genre_human}, target {target_crest:.1f} dB)."
            )

    # Drum punch insight
    if punch < target_punch - 0.15:
        insights.append(
            f"Drum punch is low ({punch:.2f} vs {genre_human} target "
            f"{target_punch:.2f}) — transients may be flattened by "
            f"over-compression in the 40-200 Hz band."
        )
        suggestions.append(
            "Use a transient shaper on the kick bus to add attack, or "
            "reduce kick-bus compression. A slower attack on the master "
            "lets the transient breathe through."
        )

    return insights, suggestions


# ── Public entry ──────────────────────────────────────────────────────────

def analyze_dynamics(audio: AudioFile, loudness: dict, genre: str) -> DynamicAnalysis:
    """Build a DynamicAnalysis from raw audio + the loudness dict from
    audio_analysis.LoudnessResult."""
    samples = audio.samples
    peak_db = _peak_db(samples)
    rms_db  = _rms_db(samples)
    crest   = round(peak_db - rms_db, 2)

    lr = float(loudness.get("loudness_range_lu", 0.0))
    is_over  = bool(loudness.get("is_over_compressed", False))
    is_under = bool(loudness.get("is_under_compressed", False))

    punch = _drum_punch_score(audio)
    s2t   = _sustained_vs_transient_ratio(audio)

    targets = get_genre_mix_targets(genre) or {}
    target_crest = float(targets.get("target_crest_factor_db", 8.0))
    target_lr    = float(targets.get("target_loudness_range_lu", 6.0))
    target_punch = float(targets.get("kick_punch_target", 0.65))

    insights, suggestions = _build_insights(
        crest=crest, lr=lr, punch=punch,
        target_crest=target_crest, target_lr=target_lr,
        target_punch=target_punch, genre=genre,
        is_over=is_over, is_under=is_under,
    )

    return DynamicAnalysis(
        crest_factor=crest,
        loudness_range_lu=round(lr, 2),
        is_over_compressed=is_over,
        is_under_compressed=is_under,
        drum_punch_score=round(punch, 3),
        sustained_vs_transient_ratio=s2t,
        insights=insights,
        suggestions=suggestions,
    )


__all__ = ["DynamicAnalysis", "analyze_dynamics"]
