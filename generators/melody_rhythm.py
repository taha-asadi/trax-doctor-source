"""Melody rhythm — extraction from source MIDI + genre rhythm generation +
rhythm variation.

A RhythmicSkeleton is a list of (beat_offset, duration_beats, is_strong_beat)
triples. The MelodyGenerator pairs each entry with one pitch from the
contour to produce a NoteEvent.

is_strong_beat: True on beats 1 and 3 of every bar (4/4 assumed). Strong
beats prefer chord tones; weak beats can use passing/neighbor tones.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Optional, Sequence


@dataclass
class RhythmicEvent:
    beat_offset:    float    # in quarter-note beats from start of phrase
    duration_beats: float
    is_strong_beat: bool


RhythmicSkeleton = list[RhythmicEvent]


# ── Strong-beat detection (4/4 assumed) ────────────────────────────────────

def is_strong_beat(beat_offset: float, beats_per_bar: int = 4) -> bool:
    """Beats 1 and 3 in 4/4 are strong. Anything within 1/16th of those
    positions counts as strong (small floating-point tolerance)."""
    pos_in_bar = beat_offset % beats_per_bar
    return any(abs(pos_in_bar - target) < 0.125 for target in (0.0, 2.0))


# ── Source rhythm extraction ───────────────────────────────────────────────

def extract_rhythm_from_source(source_melody: Sequence) -> RhythmicSkeleton:
    """Walk a list of NoteEvent-like objects (with .start_tick + .duration_ticks)
    and return their rhythm in beat-relative form.

    Source events are expected to be sorted by start_tick. If not, we sort
    defensively.

    The function reads NoteEvent attributes generically — anything with
    `start_tick`, `duration_ticks`, and an optional ticks_per_beat hint.
    """
    if not source_melody:
        return []
    # Default ticks_per_beat = 480 (our writer's convention). Source files
    # parsed by mido carry their own; callers pass that in via attribute if
    # needed.
    tpb = getattr(source_melody[0], "ticks_per_beat", 480) or 480
    sorted_notes = sorted(source_melody, key=lambda n: n.start_tick)
    out: RhythmicSkeleton = []
    for n in sorted_notes:
        bo = n.start_tick / tpb
        dur = n.duration_ticks / tpb
        out.append(RhythmicEvent(
            beat_offset=round(bo, 3),
            duration_beats=round(dur, 3),
            is_strong_beat=is_strong_beat(bo),
        ))
    return out


# ── Genre rhythm generation ───────────────────────────────────────────────

# Density profiles — how many notes per bar typically, and how they're spaced.
# These are *defaults* before genre-specific rules override.
_DENSITY_PROFILES: dict[str, dict] = {
    "sparse":  {"notes_per_bar": 4,  "subdivision": 1.0},    # quarter notes
    "medium":  {"notes_per_bar": 8,  "subdivision": 0.5},    # 8th notes
    "dense":   {"notes_per_bar": 16, "subdivision": 0.25},   # 16th notes
}


def generate_genre_rhythm(*,
                            length_bars: int = 4,
                            density: str = "medium",
                            syncopation: float = 0.2,
                            rng: Optional[random.Random] = None,
                            ) -> RhythmicSkeleton:
    """Generate a rhythm skeleton from genre density + syncopation hint.

    Args:
      length_bars:  total length in 4/4 bars
      density:      'sparse' | 'medium' | 'dense' (sub-beat granularity)
      syncopation:  0.0 = all on-beat, 1.0 = all off-beat. Skips on-beat
                    positions and adds off-beat positions proportionally.
      rng:          deterministic seed for reproducibility (tests pass one in)
    """
    rng = rng or random.Random()
    profile = _DENSITY_PROFILES.get(density, _DENSITY_PROFILES["medium"])
    subdivision = profile["subdivision"]
    total_slots = int(length_bars * 4 / subdivision)

    out: RhythmicSkeleton = []
    for i in range(total_slots):
        beat = i * subdivision
        on_beat = abs(beat - round(beat)) < 0.05
        # Probability of including this slot
        if on_beat:
            p = 1.0 - syncopation * 0.3      # mostly include on-beat
        else:
            p = syncopation * 0.7            # less likely if syncopation low
        if rng.random() < p:
            out.append(RhythmicEvent(
                beat_offset=round(beat, 3),
                duration_beats=subdivision,
                is_strong_beat=is_strong_beat(beat),
            ))
    return out


# ── Rhythm variation ──────────────────────────────────────────────────────

def vary_rhythm(skeleton: RhythmicSkeleton, *,
                  variation_intensity: float = 0.3,
                  rng: Optional[random.Random] = None,
                  ) -> RhythmicSkeleton:
    """Modify a rhythm skeleton in place-style: nudge some onsets by a 16th,
    drop a few notes, or extend durations. Higher intensity = more changes.

    Used for v2/v3 to differentiate from v1.
    """
    if not skeleton:
        return skeleton
    rng = rng or random.Random()
    out: RhythmicSkeleton = []
    for evt in skeleton:
        r = rng.random()
        if r < variation_intensity * 0.2:
            # Drop this note (silence here)
            continue
        if r < variation_intensity * 0.4:
            # Shift onset by a 16th (forward only, to avoid colliding with prev)
            new_offset = evt.beat_offset + 0.25
            out.append(RhythmicEvent(
                beat_offset=round(new_offset, 3),
                duration_beats=evt.duration_beats,
                is_strong_beat=is_strong_beat(new_offset),
            ))
        elif r < variation_intensity * 0.5:
            # Extend duration
            out.append(RhythmicEvent(
                beat_offset=evt.beat_offset,
                duration_beats=evt.duration_beats * 1.5,
                is_strong_beat=evt.is_strong_beat,
            ))
        else:
            out.append(evt)
    return out


# ── Genre density mapping ─────────────────────────────────────────────────

GENRE_DENSITY_DEFAULTS: dict[str, str] = {
    "trance":                "medium",
    "progressive_trance":    "medium",
    "techno":                "sparse",
    "peak_time_techno":      "medium",
    "driving_techno":        "medium",
    "melodic_techno":        "medium",
    "tech_house":            "medium",
    "deep_house":            "medium",
    "disco_house":           "medium",
    "big_room_edm":          "sparse",
    "future_rave_mainstage": "sparse",
    "edm_general":           "medium",
    "synthwave":             "medium",
    "future_bass":           "medium",
    "dance_pop":             "medium",
    "lo-fi_hip_hop":         "sparse",
    "ambient":               "sparse",
    "eurodance":             "medium",
    "reggaeton":             "medium",
}


def density_for_genre(genre: str) -> str:
    return GENRE_DENSITY_DEFAULTS.get(genre, "medium")
