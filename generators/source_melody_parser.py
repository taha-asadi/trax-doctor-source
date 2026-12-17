"""Source melody analyzer — Phase 2A.1.4.

Given a list of NoteEvent objects representing the user's existing melody,
produce a MelodyAnalysis with:
  - contour_shape:    best-matching shape name from melody_contours
  - rhythm_skeleton:  RhythmicSkeleton from melody_rhythm
  - pitch_range:      (min_pitch, max_pitch)
  - average_velocity: mean velocity across all notes
  - motivic_seed:     first 3 pitches (preserved in "reimagine" mode)

The contour detection is heuristic: we walk the pitch sequence, sample
its trajectory, and match against the 8 shapes by minimizing squared
deviation from each.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Optional, Sequence

from generators.melody_rhythm   import RhythmicSkeleton, extract_rhythm_from_source


logger = logging.getLogger(__name__)


@dataclass
class MelodyAnalysis:
    contour_shape:    str
    rhythm_skeleton:  RhythmicSkeleton
    pitch_range:      tuple[int, int]
    average_velocity: int
    motivic_seed:     list[int]                 # first 3 pitches
    note_count:       int = 0
    avg_pitch:        Optional[float] = None
    pitch_trajectory: list[int] = field(default_factory=list)


def parse_source_melody(source_melody: Sequence) -> MelodyAnalysis:
    """Analyze a list of NoteEvent-like objects. Empty input returns a
    minimal MelodyAnalysis with safe defaults."""
    if not source_melody:
        return MelodyAnalysis(
            contour_shape="arch",
            rhythm_skeleton=[],
            pitch_range=(60, 60),
            average_velocity=95,
            motivic_seed=[],
            note_count=0,
        )

    notes = sorted(source_melody, key=lambda n: n.start_tick)
    pitches = [n.pitch for n in notes]
    velocities = [n.velocity for n in notes]

    pitch_range = (min(pitches), max(pitches))
    avg_velocity = int(round(sum(velocities) / len(velocities)))
    motivic_seed = pitches[:3]
    rhythm_skeleton = extract_rhythm_from_source(notes)
    contour = _detect_contour(pitches)
    avg_pitch = sum(pitches) / len(pitches)

    return MelodyAnalysis(
        contour_shape=contour,
        rhythm_skeleton=rhythm_skeleton,
        pitch_range=pitch_range,
        average_velocity=avg_velocity,
        motivic_seed=motivic_seed,
        note_count=len(notes),
        avg_pitch=avg_pitch,
        pitch_trajectory=list(pitches),
    )


# ── Contour detection ──────────────────────────────────────────────────────

def _detect_contour(pitches: list[int]) -> str:
    """Compare the source pitch trajectory against each known contour shape
    (normalized to scale-degree-ish numbers) and return the best fit.

    Heuristic: compute net direction + peak position. The combination uniquely
    determines the shape family.
    """
    n = len(pitches)
    if n < 2:
        return "plateau"

    # Net direction
    net = pitches[-1] - pitches[0]
    abs_range = max(pitches) - min(pitches)
    if abs_range == 0:
        return "plateau"
    norm_net = net / abs_range if abs_range else 0

    # Find peak + valley positions (as fractions of phrase length)
    peak_idx   = pitches.index(max(pitches))
    valley_idx = pitches.index(min(pitches))
    peak_pos   = peak_idx / max(1, n - 1)
    valley_pos = valley_idx / max(1, n - 1)

    # Decision tree
    # Plateau: small range relative to phrase length
    if abs_range <= 2:
        return "plateau"

    # Strong net direction up
    if norm_net > 0.6:
        return "ascending"
    # Strong net direction down
    if norm_net < -0.6:
        return "descending"

    # Arch: peak in middle third
    if 0.3 <= peak_pos <= 0.7 and peak_pos != valley_pos:
        return "arch"
    # Valley: valley in middle third
    if 0.3 <= valley_pos <= 0.7 and peak_pos != valley_pos:
        return "valley"

    # ascending_with_resolution: high middle, low end
    if peak_pos > 0.3 and pitches[-1] - pitches[0] < abs_range * 0.3:
        return "ascending_with_resolution"

    # Zigzag detection: count direction changes
    direction_changes = 0
    for i in range(1, n - 1):
        prev_dir = pitches[i] - pitches[i - 1]
        next_dir = pitches[i + 1] - pitches[i]
        if prev_dir * next_dir < 0:
            direction_changes += 1
    if direction_changes >= n * 0.5:
        return "zigzag"

    # Default
    return "arch"
