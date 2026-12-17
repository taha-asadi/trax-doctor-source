"""Harmonic analysis — Phase 2A.3.

Audio-based rough chord detection. We deliberately don't reach for heavy
chord-extraction libraries (autochord/madmom) — for the comparison
engine's needs we only need:
  - chord variety count (unique chords seen across the track)
  - harmonic stagnation (how much one chord dominates)
  - modal character (natural minor / dorian / etc, derived from chroma)
  - confidence flag (audio is noisier than MIDI)

Implementation: window the audio into ~2-second frames, compute chroma
per frame, match each frame's chroma against the 12 major + 12 minor
triad templates, pick the top match. Smooth with a 3-frame median filter
to suppress jitter. Then count unique chord names + compute the dominant
chord's share for stagnation.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

import numpy as np

from audio_analysis.audio_loader import AudioFile
from audio_analysis.key_detection  import KeyResult, _PITCH_NAMES


# Triad templates (energy at chord tones, less at non-chord tones)
_MAJOR_TRIAD = np.array([1.0, 0.0, 0.0, 0.0, 1.0, 0.0,
                          0.0, 1.0, 0.0, 0.0, 0.0, 0.0])
_MINOR_TRIAD = np.array([1.0, 0.0, 0.0, 1.0, 0.0, 0.0,
                          0.0, 1.0, 0.0, 0.0, 0.0, 0.0])


@dataclass
class ChordDetection:
    chord_name:     str             # e.g. "Am", "C", "Gm"
    start_time_sec: float
    duration_sec:   float
    confidence:     float

    def to_dict(self) -> dict:
        return self.__dict__.copy()


@dataclass
class HarmonicResult:
    chord_progression:    list[ChordDetection] = field(default_factory=list)
    chord_variety:        int                  = 0
    harmonic_stagnation:  float                = 0.0
    modal_character:      str                  = "unknown"
    confidence:           float                = 0.5

    def to_dict(self) -> dict:
        return {
            "chord_progression":   [c.to_dict() for c in self.chord_progression],
            "chord_variety":       self.chord_variety,
            "harmonic_stagnation": self.harmonic_stagnation,
            "modal_character":     self.modal_character,
            "confidence":          self.confidence,
        }


def _match_chord(chroma_vec: np.ndarray) -> tuple[str, float]:
    """Return (chord_name, score) for the best-matching triad template."""
    best = ("", -np.inf)
    for root_pc in range(12):
        rotated_maj = np.roll(_MAJOR_TRIAD, root_pc)
        rotated_min = np.roll(_MINOR_TRIAD, root_pc)
        score_maj = float(np.dot(chroma_vec, rotated_maj))
        score_min = float(np.dot(chroma_vec, rotated_min))
        if score_maj > best[1]:
            best = (_PITCH_NAMES[root_pc], score_maj)
        if score_min > best[1]:
            best = (_PITCH_NAMES[root_pc] + "m", score_min)
    return best


def _median_filter_chords(chords: list[str], window: int = 3) -> list[str]:
    """Replace each chord with the mode of its window (suppress jitter)."""
    if window < 2 or len(chords) <= window:
        return chords
    out: list[str] = []
    half = window // 2
    for i in range(len(chords)):
        a, b = max(0, i - half), min(len(chords), i + half + 1)
        slot = chords[a:b]
        # mode (first encountered if tied)
        counts: dict[str, int] = {}
        for c in slot: counts[c] = counts.get(c, 0) + 1
        out.append(max(counts, key=counts.get))
    return out


def _infer_modal_character(chroma_avg: np.ndarray,
                              detected_key: KeyResult) -> str:
    """Compare the chroma distribution against scale templates rotated to
    the detected tonic to guess natural-minor / dorian / etc."""
    try:
        root_pc = _PITCH_NAMES.index(detected_key.key)
    except ValueError:
        return "unknown"

    templates = {
        # Each is a degrees-from-tonic pattern (12-vec).
        "natural_minor":  [1, 0, 1, 1, 0, 1, 0, 1, 1, 0, 1, 0],
        "harmonic_minor": [1, 0, 1, 1, 0, 1, 0, 1, 1, 0, 0, 1],
        "dorian":         [1, 0, 1, 1, 0, 1, 0, 1, 0, 1, 1, 0],
        "phrygian":       [1, 1, 0, 1, 0, 1, 0, 1, 1, 0, 1, 0],
        "natural_major":  [1, 0, 1, 0, 1, 1, 0, 1, 0, 1, 0, 1],
        "mixolydian":     [1, 0, 1, 0, 1, 1, 0, 1, 0, 1, 1, 0],
    }
    best_name, best_score = "unknown", -np.inf
    for name, template in templates.items():
        rotated = np.roll(np.array(template, dtype=float), root_pc)
        score = float(np.dot(chroma_avg, rotated))
        if score > best_score:
            best_score, best_name = score, name
    return best_name


def analyze_harmonic(audio: AudioFile,
                      detected_key: Optional[KeyResult] = None,
                      ) -> HarmonicResult:
    import librosa
    samples = audio.samples
    sr      = audio.sample_rate

    # Per-frame chroma. We use a moderate hop so each frame covers ~0.5s
    # of audio — chords change at ~1-4 second resolution in most music.
    hop = sr // 2
    chroma = librosa.feature.chroma_cqt(y=samples, sr=sr, hop_length=hop)
    n_frames = chroma.shape[1]
    if n_frames == 0:
        return HarmonicResult(confidence=0.0)

    # Frame-level chord matches
    chords_per_frame: list[str] = []
    scores_per_frame: list[float] = []
    for i in range(n_frames):
        v = chroma[:, i]
        if v.sum() <= 0:
            chords_per_frame.append("")
            scores_per_frame.append(0.0)
            continue
        v = v / v.sum()
        name, score = _match_chord(v)
        chords_per_frame.append(name)
        scores_per_frame.append(score)

    # Smooth + collapse consecutive duplicates
    smoothed = _median_filter_chords(chords_per_frame, window=5)
    progression: list[ChordDetection] = []
    if smoothed:
        cur_chord = smoothed[0]
        cur_start_frame = 0
        for i in range(1, n_frames):
            if smoothed[i] != cur_chord:
                start_t = cur_start_frame * hop / sr
                end_t   = i * hop / sr
                if cur_chord and (end_t - start_t) >= 0.5:
                    progression.append(ChordDetection(
                        chord_name=cur_chord,
                        start_time_sec=round(start_t, 2),
                        duration_sec=round(end_t - start_t, 2),
                        confidence=0.6,
                    ))
                cur_chord = smoothed[i]
                cur_start_frame = i
        # Close the trailing chord
        end_t = n_frames * hop / sr
        start_t = cur_start_frame * hop / sr
        if cur_chord and (end_t - start_t) >= 0.5:
            progression.append(ChordDetection(
                chord_name=cur_chord,
                start_time_sec=round(start_t, 2),
                duration_sec=round(end_t - start_t, 2),
                confidence=0.6,
            ))

    # Aggregate stats
    chord_names = [c.chord_name for c in progression]
    unique_chords = len(set(chord_names))
    if chord_names:
        from collections import Counter
        counts = Counter(chord_names)
        most_common_n = counts.most_common(1)[0][1]
        stagnation = round(most_common_n / len(chord_names), 3)
    else:
        stagnation = 0.0

    # Modal character + confidence
    chroma_avg = chroma.mean(axis=1)
    if chroma_avg.sum() > 0:
        chroma_avg = chroma_avg / chroma_avg.sum()
    modal = _infer_modal_character(chroma_avg, detected_key) if detected_key else "unknown"
    confidence = float(np.clip(np.mean(scores_per_frame), 0.0, 1.0)) if scores_per_frame else 0.5

    return HarmonicResult(
        chord_progression=progression,
        chord_variety=unique_chords,
        harmonic_stagnation=stagnation,
        modal_character=modal,
        confidence=round(confidence, 3),
    )


__all__ = ["ChordDetection", "HarmonicResult", "analyze_harmonic"]
