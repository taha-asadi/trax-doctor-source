"""Voicing strategies — convert a ChordSpec into MIDI pitch lists.

Three strategies, each returning a sorted list of MIDI pitches:
  tight_voicing    — all chord tones within one octave starting near C4
  spread_voicing   — bass note an octave below, mid + upper voices stacked
  extended_voicing — spread + 9th/11th/13th in upper octave for color

The functions return integer MIDI pitches (0–127). Callers compose
NoteEvent(pitch, start_tick, duration_ticks, velocity) for the rhythmic
layer.
"""

from __future__ import annotations

from generators.chord_parser import ChordSpec, PITCH_CLASS, root_pitch_class


# ── Quality → triad intervals (in semitones from root) ─────────────────────

_QUALITY_TRIAD: dict[str, list[int]] = {
    "maj":  [0, 4, 7],
    "min":  [0, 3, 7],
    "dim":  [0, 3, 6],
    "aug":  [0, 4, 8],
    "sus2": [0, 2, 7],
    "sus4": [0, 5, 7],
}

# Default interval for each scale degree (used to apply alterations and
# extension semitones)
_DEGREE_DEFAULT_INTERVAL: dict[int, int] = {
    5:  7,    # perfect 5th
    7:  10,   # dominant 7th (b7) — overridden for maj7 / dim7
    9:  14,   # major 9th
    11: 17,   # perfect 11th
    13: 21,   # major 13th
}


def chord_intervals(spec: ChordSpec) -> list[int]:
    """Return the chord's interval set (semitones above root), with
    alterations applied. Sorted, deduplicated."""
    intervals: list[int] = list(_QUALITY_TRIAD.get(spec.quality, [0, 4, 7]))

    # 7th — depends on seventh_type
    if 7 in spec.extensions:
        if spec.seventh_type == "maj":
            intervals.append(11)
        elif spec.seventh_type == "dim":
            intervals.append(9)
        else:  # dom (default)
            intervals.append(10)

    if 6 in spec.extensions:
        intervals.append(9)         # added 6th (= major 6th, 9 semitones)
    if 9 in spec.extensions:
        intervals.append(14)
    if 11 in spec.extensions:
        intervals.append(17)
    if 13 in spec.extensions:
        intervals.append(21)

    # Apply alterations — replace the default degree interval with the altered one
    for degree, sign in spec.alterations.items():
        if not isinstance(degree, int):
            continue                 # "bass" key etc.
        default = _DEGREE_DEFAULT_INTERVAL.get(degree)
        if default is None:
            continue                 # don't know how to alter this degree
        delta = 1 if sign == "#" else -1
        altered = default + delta
        # Remove the unaltered if present (also remove the b7 form if degree==7)
        if default in intervals:
            intervals.remove(default)
        # For degree 5 + dim quality the triad already has 6 (b5) — drop a
        # duplicate
        if altered in intervals:
            continue
        intervals.append(altered)

    return sorted(set(intervals))


def chord_pitches(spec: ChordSpec, octave: int = 4) -> list[int]:
    """Return MIDI pitches for the chord with root at the given octave.
    `octave=4` puts the root at C4 = 60 (MIDI convention).
    """
    base = 12 * (octave + 1) + root_pitch_class(spec)
    intervals = chord_intervals(spec)
    return [base + i for i in intervals]


# ── Voicing strategies ─────────────────────────────────────────────────────

TIGHT_MIDI_LOW   = 48     # C3
TIGHT_MIDI_HIGH  = 72     # C5

SPREAD_MIDI_LOW  = 36     # C2
SPREAD_MIDI_HIGH = 72     # C5

EXT_MIDI_LOW     = 36     # C2
EXT_MIDI_HIGH    = 84     # C6


def tight_voicing(spec: ChordSpec, *,
                   midi_low: int = TIGHT_MIDI_LOW,
                   midi_high: int = TIGHT_MIDI_HIGH) -> list[int]:
    """All chord tones within ~12 semitones, starting near C4.
    Suitable for sustained pads."""
    pitches = chord_pitches(spec, octave=4)
    # Fold any pitch above midi_high down by an octave; fold below midi_low up.
    folded = []
    for p in pitches:
        while p > midi_high:
            p -= 12
        while p < midi_low:
            p += 12
        folded.append(p)
    return sorted(set(folded))


def spread_voicing(spec: ChordSpec, *,
                    midi_low: int = SPREAD_MIDI_LOW,
                    midi_high: int = SPREAD_MIDI_HIGH) -> list[int]:
    """Bass note an octave below the chord, with middle + upper voices stacked.
    Suitable for piano/keys."""
    base_pitches = chord_pitches(spec, octave=4)        # root at C4
    # Add a bass note an octave below the root
    bass = base_pitches[0] - 12
    while bass < midi_low:
        bass += 12
    # Ensure all base pitches sit within the bound
    base = []
    for p in base_pitches:
        while p > midi_high:
            p -= 12
        base.append(p)
    return sorted(set([bass] + base))


def extended_voicing(spec: ChordSpec, *,
                      midi_low: int = EXT_MIDI_LOW,
                      midi_high: int = EXT_MIDI_HIGH) -> list[int]:
    """Spread voicing + 9th/11th/13th color tones in the upper octave.
    Suitable for breakdowns and atmospheric sections."""
    pitches = list(spread_voicing(spec, midi_low=midi_low, midi_high=midi_high))

    # Add upper-octave color tones if not already present
    intervals = chord_intervals(spec)
    root_pc   = root_pitch_class(spec)
    upper_octave_base = 12 * (5 + 1) + root_pc          # C5 + root = root of upper octave

    color_intervals: list[int] = []
    if 9 not in spec.extensions:
        color_intervals.append(14)   # M9
    if 11 not in spec.extensions and spec.quality != "maj":
        color_intervals.append(17)   # P11 (avoid on major — clashes with the 3rd)
    if 13 not in spec.extensions and spec.quality != "dim":
        color_intervals.append(21)   # M13

    # Pick at most two color tones (avoid clutter)
    for interval in color_intervals[:2]:
        p = upper_octave_base + interval - 12   # one octave up from C5+root
        # Push into [midi_low, midi_high]
        while p > midi_high:
            p -= 12
        while p < midi_low:
            p += 12
        pitches.append(p)

    return sorted(set(pitches))
