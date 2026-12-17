"""Key detection — Phase 2A.3.

Chromagram + Krumhansl–Kessler key profile matching. Produces (key, mode,
confidence) and the underlying chroma distribution.

Krumhansl–Kessler profiles are the standard reference for major and minor
key strengths. We compute the 12-bin chromagram (CQT-based), normalize to
a 12-vector, and correlate against all 24 rotations of the major/minor
templates. The best correlation wins.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from audio_analysis.audio_loader import AudioFile


# Krumhansl–Kessler key profiles (normalized correlations of pitch-class
# salience for major and minor mode tonics at pc=0).
_KK_MAJOR = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09,
                       2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
_KK_MINOR = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53,
                       2.54, 4.75, 3.98, 2.69, 3.34, 3.17])

_PITCH_NAMES = ["C", "C#", "D", "Eb", "E", "F",
                "F#", "G", "Ab", "A", "Bb", "B"]


@dataclass
class KeyResult:
    key:                 str            # e.g. "A"
    mode:                str            # "major" | "minor"
    confidence:          float          # 0..1
    chroma_distribution: list[float]    # 12-element pitch-class energies (normalized)
    second_best:         dict           # {'key': ..., 'mode': ..., 'score': ...}

    def to_dict(self) -> dict:
        return {
            "key":                 self.key,
            "mode":                self.mode,
            "confidence":          self.confidence,
            "chroma_distribution": list(self.chroma_distribution),
            "second_best":         dict(self.second_best),
        }


def _chromagram_normalized(audio: AudioFile) -> np.ndarray:
    """Average CQT chromagram across time, normalized to sum to 1."""
    import librosa
    chroma = librosa.feature.chroma_cqt(y=audio.samples, sr=audio.sample_rate)
    avg = chroma.mean(axis=1)
    total = float(avg.sum())
    if total <= 0:
        return np.ones(12) / 12.0
    return (avg / total).astype(np.float64)


def _score_all_keys(chroma: np.ndarray) -> list[tuple[float, int, str]]:
    """Pearson-correlate the chroma vector against every rotation of the
    major and minor profiles. Returns list of (score, root_pc, mode)
    sorted descending by score."""
    scores: list[tuple[float, int, str]] = []
    for root_pc in range(12):
        rotated_major = np.roll(_KK_MAJOR, root_pc)
        rotated_minor = np.roll(_KK_MINOR, root_pc)
        score_major = float(np.corrcoef(chroma, rotated_major)[0, 1])
        score_minor = float(np.corrcoef(chroma, rotated_minor)[0, 1])
        scores.append((score_major, root_pc, "major"))
        scores.append((score_minor, root_pc, "minor"))
    scores.sort(key=lambda t: -t[0])
    return scores


def detect_key(audio: AudioFile) -> KeyResult:
    chroma = _chromagram_normalized(audio)
    scores = _score_all_keys(chroma)
    best_score, root_pc, mode = scores[0]
    second = scores[1]

    # Confidence: gap between best and second-best, clamped to [0, 1].
    # KK correlations are typically in [-0.5, 0.95]; a healthy gap is ~0.10.
    gap = best_score - second[0]
    confidence = max(0.05, min(1.0, gap * 5.0))   # gap of 0.2 → confidence 1.0

    return KeyResult(
        key=_PITCH_NAMES[root_pc],
        mode=mode,
        confidence=round(confidence, 3),
        chroma_distribution=[round(float(x), 4) for x in chroma],
        second_best={
            "key":   _PITCH_NAMES[second[1]],
            "mode":  second[2],
            "score": round(second[0], 3),
        },
    )


__all__ = ["KeyResult", "detect_key"]
