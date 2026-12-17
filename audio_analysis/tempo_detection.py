"""Tempo detection — Phase 2A.3.

Wraps librosa.beat.beat_track and adds:
  - confidence via beat-strength variance
  - is_stable / bpm_variations from a sliding window over the track
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from audio_analysis.audio_loader import AudioFile


@dataclass
class TempoResult:
    bpm:             float
    confidence:      float           # 0..1
    is_stable:       bool
    bpm_variations:  list[float] = field(default_factory=list)

    def to_dict(self) -> dict:
        return self.__dict__.copy()


def _windowed_tempi(samples: np.ndarray, sr: int,
                      window_sec: float = 20.0, hop_sec: float = 10.0,
                      ) -> list[float]:
    """Estimate tempo over sliding windows to detect tempo variation.
    Returns the list of per-window BPM estimates."""
    import librosa
    n = samples.shape[0]
    win = int(window_sec * sr)
    hop = int(hop_sec * sr)
    if n <= win:
        return []
    out: list[float] = []
    for start in range(0, n - win, hop):
        chunk = samples[start:start + win]
        try:
            bpm = float(librosa.feature.tempo(y=chunk, sr=sr)[0])
        except Exception:
            continue
        if bpm > 0:
            out.append(round(bpm, 1))
    return out


def detect_tempo(audio: AudioFile) -> TempoResult:
    """Primary BPM estimate via librosa.beat.beat_track."""
    import librosa
    samples = audio.samples.astype(np.float32)
    sr = audio.sample_rate

    # Primary estimate
    try:
        tempo, beats = librosa.beat.beat_track(y=samples, sr=sr, units="frames")
        tempo = float(tempo) if np.ndim(tempo) == 0 else float(np.atleast_1d(tempo)[0])
    except Exception:
        tempo, beats = 0.0, np.array([])

    # Confidence proxy: variance of inter-beat intervals (lower = more stable).
    # We map low variance → high confidence.
    confidence = 0.5
    if len(beats) >= 3:
        intervals = np.diff(librosa.frames_to_time(beats, sr=sr))
        if intervals.size > 1 and intervals.mean() > 0:
            cv = float(np.std(intervals) / intervals.mean())   # coefficient of variation
            # cv of 0 → confidence 1.0; cv of 0.5+ → confidence ~0.2
            confidence = max(0.1, min(1.0, 1.0 - 1.5 * cv))
    confidence = round(confidence, 3)

    # Stability check via windowed tempi
    variations = _windowed_tempi(samples, sr)
    if variations:
        med = float(np.median(variations))
        spread = float(np.max(variations) - np.min(variations))
        is_stable = spread <= 2.0     # ≤ 2 BPM variation across the track
    else:
        med = tempo
        is_stable = True

    return TempoResult(
        bpm=round(tempo if tempo > 0 else med, 2),
        confidence=confidence,
        is_stable=bool(is_stable),
        bpm_variations=variations,
    )


__all__ = ["TempoResult", "detect_tempo"]
