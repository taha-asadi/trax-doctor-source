"""Structure detection — Phase 2A.3.

Section boundary detection via librosa's recurrence-matrix segmentation,
followed by heuristic section labeling based on energy curves and
section duration. Audio-only structure detection is inherently fuzzy
(no DAW arrangement markers), so this aims for "roughly right":
identifies boundaries and labels them with section types that are
useful to producers.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

import numpy as np

from audio_analysis.audio_loader import AudioFile


@dataclass
class Section:
    start_time_sec:  float
    end_time_sec:    float
    duration_sec:    float
    section_type:    str             # 'intro' | 'build' | 'drop' | 'breakdown' | 'outro' | 'verse' | 'unknown'
    energy_level:    float           # 0..1 (normalized RMS in section)

    def to_dict(self) -> dict:
        return self.__dict__.copy()


@dataclass
class StructureResult:
    sections:       list[Section]    = field(default_factory=list)
    total_sections: int              = 0

    def to_dict(self) -> dict:
        return {
            "sections":       [s.to_dict() for s in self.sections],
            "total_sections": self.total_sections,
        }


# Target rough section count: an EDM/pop track usually has 5–10 sections.
_TARGET_SECTIONS_MIN = 4
_TARGET_SECTIONS_MAX = 12


def _segment_boundaries(audio: AudioFile) -> list[float]:
    """Use librosa.segment.agglomerative on CQT-derived features. Returns
    boundary times in seconds, including 0.0 and duration."""
    import librosa
    samples = audio.samples
    sr      = audio.sample_rate
    cqt = np.abs(librosa.cqt(samples, sr=sr, hop_length=512, n_bins=84))
    # Beat-synchronous features for stable segmentation
    try:
        tempo, beats = librosa.beat.beat_track(y=samples, sr=sr, hop_length=512)
        if len(beats) >= 4:
            cqt = librosa.util.sync(cqt, beats, aggregate=np.mean)
    except Exception:
        beats = np.array([])

    n_frames = cqt.shape[1]
    if n_frames < _TARGET_SECTIONS_MIN:
        return [0.0, audio.duration_seconds]

    # Agglomerative segmentation. The clusters parameter controls how many
    # boundaries we get; we aim for a sane range.
    target_k = max(_TARGET_SECTIONS_MIN, min(_TARGET_SECTIONS_MAX, n_frames // 8))
    try:
        bound_frames = librosa.segment.agglomerative(cqt, k=target_k)
    except Exception:
        return [0.0, audio.duration_seconds]

    # Convert frames → time. If we synced to beats, the frame index is a
    # beat index; map through beats. Otherwise it's a raw CQT frame.
    if len(beats) >= 4:
        # Clamp beat indices into range (agglomerative can return an index
        # equal to n_clusters, which sits one past the last beat).
        clamped = np.clip(bound_frames, 0, len(beats) - 1)
        bound_times = librosa.frames_to_time(beats[clamped], sr=sr,
                                                hop_length=512)
    else:
        bound_times = librosa.frames_to_time(bound_frames, sr=sr,
                                                hop_length=512)
    out = sorted(set([0.0] + [float(t) for t in bound_times] +
                       [float(audio.duration_seconds)]))
    return out


def _section_energy(samples: np.ndarray, sr: int,
                      start: float, end: float) -> float:
    """Normalized RMS energy in [start, end]. Returns 0..1 scaled later
    by the caller against the loudest section."""
    s = int(start * sr)
    e = int(min(end * sr, samples.shape[0]))
    if e <= s:
        return 0.0
    seg = samples[s:e]
    return float(np.sqrt(np.mean(seg.astype(np.float64) ** 2)))


def _label_section(idx: int, n_sections: int,
                     energy: float, max_energy: float,
                     duration: float) -> str:
    """Heuristic labels based on position + energy + duration."""
    normalized_e = energy / max(max_energy, 1e-9)
    is_first = idx == 0
    is_last  = idx == n_sections - 1

    if is_first and normalized_e < 0.4:
        return "intro"
    if is_last and normalized_e < 0.6:
        return "outro"
    if normalized_e >= 0.85:
        return "drop"
    if 0.55 <= normalized_e < 0.85:
        return "build"
    if normalized_e < 0.35:
        return "breakdown"
    return "verse"


def detect_structure(audio: AudioFile) -> StructureResult:
    boundaries = _segment_boundaries(audio)
    if len(boundaries) < 3:
        # Single-block fallback
        return StructureResult(
            sections=[Section(
                start_time_sec=0.0, end_time_sec=audio.duration_seconds,
                duration_sec=audio.duration_seconds,
                section_type="unknown", energy_level=0.5,
            )],
            total_sections=1,
        )

    # Build sections from consecutive boundary pairs
    pairs = list(zip(boundaries[:-1], boundaries[1:]))
    energies = [_section_energy(audio.samples, audio.sample_rate, a, b)
                  for a, b in pairs]
    max_e = max(energies) if energies else 1.0

    sections: list[Section] = []
    for i, ((a, b), e) in enumerate(zip(pairs, energies)):
        duration = round(b - a, 2)
        if duration < 0.5:
            # Skip sliver boundaries from segmentation noise
            continue
        sections.append(Section(
            start_time_sec=round(a, 2),
            end_time_sec=round(b, 2),
            duration_sec=duration,
            section_type=_label_section(i, len(pairs), e, max_e, duration),
            energy_level=round(e / max(max_e, 1e-9), 3),
        ))

    if not sections:
        sections.append(Section(
            start_time_sec=0.0, end_time_sec=audio.duration_seconds,
            duration_sec=audio.duration_seconds,
            section_type="unknown", energy_level=0.5,
        ))

    return StructureResult(sections=sections, total_sections=len(sections))


__all__ = ["Section", "StructureResult", "detect_structure"]
