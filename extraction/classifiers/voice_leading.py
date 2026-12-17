"""Voice-leading motion classifier between two chord names.

Heuristic v1 per Step 3 brief:
  - stepwise_descent: all voices move down by ≤ 2 semitones
  - common_tone:      ≥ 1 voice stays the same
  - leap:             any voice moves by > 5 semitones
  - oblique:          ≥ 1 stays, others move
  - contrary:         voices move in opposite directions
  - parallel:         all voices move in same direction by same interval

Compares minimal-distance voicing pairings: for each note in `from_chord`,
find the closest note in `to_chord` within an octave. Doesn't try to do
optimal smooth voice-leading (Roeder/Tymoczko style) — that's overkill for
the pattern-discovery use case.
"""

from __future__ import annotations

from .roman_numeral import parse_chord, _PITCH_TO_PC  # type: ignore


# Chord-quality → list of interval offsets from root
_QUALITY_INTERVALS = {
    "maj":   [0, 4, 7],
    "min":   [0, 3, 7],
    "dim":   [0, 3, 6],
    "aug":   [0, 4, 8],
    "sus2":  [0, 2, 7],
    "sus4":  [0, 5, 7],
    "maj7":  [0, 4, 7, 11],
    "min7":  [0, 3, 7, 10],
    "dom7":  [0, 4, 7, 10],
    "dim7":  [0, 3, 6, 9],
    "maj9":  [0, 4, 7, 11, 14],
    "min9":  [0, 3, 7, 10, 14],
    "dom9":  [0, 4, 7, 10, 14],
    "min11": [0, 3, 7, 10, 14, 17],
}


def _chord_voicing(chord_str: str, octave: int = 4) -> list[int]:
    """Render chord_str into absolute MIDI pitches in the given octave.
    Returns [] if the chord can't be parsed."""
    root_pc, quality = parse_chord(chord_str)
    if root_pc is None or quality is None:
        return []
    base = 12 * (octave + 1) + root_pc   # MIDI: C4 = 60 = 12*(4+1)+0
    intervals = _QUALITY_INTERVALS.get(quality, [0, 4, 7])
    return sorted(base + i for i in intervals)


def _pair_voices(from_v: list[int], to_v: list[int]) -> list[tuple[int, int]]:
    """Pair each from-voice to its closest to-voice. Voices are matched by
    minimal-distance greedy assignment (with octave equivalence)."""
    pairs: list[tuple[int, int]] = []
    used: set[int] = set()
    for fp in from_v:
        best = None
        best_dist = 999
        for j, tp in enumerate(to_v):
            if j in used:
                continue
            # Octave-equivalent distance
            d = ((tp - fp) % 12)
            if d > 6:
                d -= 12
            if abs(d) < best_dist:
                best_dist = abs(d)
                best = (j, fp + d)
        if best is not None:
            used.add(best[0])
            pairs.append((fp, best[1]))
    return pairs


def classify_voice_leading(from_chord: str, to_chord: str) -> str:
    """Classify the motion pattern from `from_chord` to `to_chord`.
    Returns one of: stepwise_descent, common_tone, leap, oblique, contrary,
    parallel, ambiguous."""
    from_v = _chord_voicing(from_chord)
    to_v   = _chord_voicing(to_chord)
    if not from_v or not to_v:
        return "ambiguous"

    pairs = _pair_voices(from_v, to_v)
    if not pairs:
        return "ambiguous"

    deltas = [t - f for f, t in pairs]
    nonzero = [d for d in deltas if d != 0]

    # leap — any individual voice moves > P5
    if any(abs(d) > 5 for d in deltas):
        return "leap"

    # all voices stayed
    if not nonzero:
        return "common_tone"

    # common_tone — at least 2 voices stayed; dominant feature is the shared tones
    stayed_count = sum(1 for d in deltas if d == 0)
    if stayed_count >= 2:
        return "common_tone"

    # exactly one voice stayed, others moved
    if stayed_count == 1:
        # parallel needs 2+ moved voices sharing direction+magnitude
        if len(nonzero) >= 2 and all(d == nonzero[0] for d in nonzero):
            return "parallel"
        return "oblique"

    # stepwise_descent — all moved, all down, all ≤ 2 semitones
    if all(d < 0 for d in deltas) and all(abs(d) <= 2 for d in deltas):
        return "stepwise_descent"

    # parallel — all voices moved same direction same magnitude
    if all(d == deltas[0] for d in deltas):
        return "parallel"

    # contrary — voices split direction
    if any(d > 0 for d in deltas) and any(d < 0 for d in deltas):
        return "contrary"

    return "stepwise_descent" if all(d < 0 for d in deltas) else "ambiguous"
