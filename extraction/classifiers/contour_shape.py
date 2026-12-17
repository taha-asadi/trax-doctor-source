"""Melodic contour shape classifier.

Heuristic v1 per Step 3 brief: take an interval sequence (consecutive
pitch deltas) and classify direction.

Classes:
  - ascending_scalar:  monotonic up by small steps (≤4 semitones each)
  - descending_scalar: monotonic down by small steps
  - arch:              up then down (peak in the middle third)
  - valley:            down then up (trough in the middle third)
  - plateau:           little or no pitch motion
  - stepwise:          mostly small intervals, no clear direction
  - leap_based:        contains a leap > perfect 5th (7 semitones)
  - wave:              alternating up/down (no net direction, multiple turns)

The classifier first extracts the interval sequence from a list of NoteEvent
(taking pitch deltas), then matches against the rules above in priority order.
"""

from __future__ import annotations

from typing import Iterable

LEAP_THRESHOLD_SEMITONES = 7


def intervals_from_notes(notes: Iterable) -> list[int]:
    """Return [pitch_i+1 - pitch_i, ...] for consecutive notes (sorted by start)."""
    sorted_notes = sorted(notes, key=lambda n: n.start_beats)
    intervals = []
    for prev, cur in zip(sorted_notes, sorted_notes[1:]):
        intervals.append(cur.pitch - prev.pitch)
    return intervals


def classify_contour(intervals: list[int]) -> str:
    """Match an interval sequence to one of 8 contour classes."""
    if not intervals:
        return "plateau"

    n = len(intervals)
    abs_total = sum(abs(i) for i in intervals)

    # plateau: very little pitch motion across the phrase
    if abs_total <= 2:
        return "plateau"

    # leap_based: any single interval > perfect 5th
    if any(abs(i) > LEAP_THRESHOLD_SEMITONES for i in intervals):
        return "leap_based"

    ups   = sum(1 for i in intervals if i > 0)
    downs = sum(1 for i in intervals if i < 0)
    net   = sum(intervals)

    # Strictly monotonic by small steps
    if ups == n and all(0 < i <= 4 for i in intervals):
        return "ascending_scalar"
    if downs == n and all(-4 <= i < 0 for i in intervals):
        return "descending_scalar"

    # Find the peak/valley position to detect arch/valley
    # Walk the cumulative pitch contour and find the position of max/min
    cum = [0]
    for i in intervals:
        cum.append(cum[-1] + i)
    peak_idx = cum.index(max(cum))
    valley_idx = cum.index(min(cum))

    middle_third_start = n / 3.0
    middle_third_end   = 2.0 * n / 3.0

    # arch: cumulative reaches max in middle third, ends near start level
    if middle_third_start <= peak_idx <= middle_third_end and abs(net) < abs_total * 0.4 and cum[peak_idx] > 0:
        return "arch"

    # valley: cumulative reaches min in middle third, ends near start level
    if middle_third_start <= valley_idx <= middle_third_end and abs(net) < abs_total * 0.4 and cum[valley_idx] < 0:
        return "valley"

    # wave: multiple direction turns, no net direction
    turns = sum(
        1 for a, b in zip(intervals, intervals[1:])
        if (a > 0) != (b > 0) and a != 0 and b != 0
    )
    if turns >= 2 and abs(net) < abs_total * 0.3:
        return "wave"

    # Default: stepwise (mostly small intervals)
    return "stepwise"


def interval_pattern_str(intervals: list[int]) -> str:
    """Render interval sequence as 'M2-m2-P5' style string. Used by owned-source
    melodic_contour rows where the full pattern is captured."""
    if not intervals:
        return ""

    NAMES = {
        0: "P1", 1: "m2", 2: "M2", 3: "m3", 4: "M3", 5: "P4", 6: "TT",
        7: "P5", 8: "m6", 9: "M6", 10: "m7", 11: "M7", 12: "P8",
    }
    parts = []
    for i in intervals:
        sign = "-" if i < 0 else "+"
        n = NAMES.get(abs(i) % 12, f"{abs(i)}st")
        if abs(i) >= 12:
            n = "P8" if abs(i) == 12 else f"{n}+"
        parts.append(f"{sign}{n}")
    return ",".join(parts)


def rhythmic_pattern_hash(notes: Iterable) -> str:
    """Short hash of a phrase's rhythmic pattern (duration-class sequence).

    Quantizes durations to {16, 8, q, h, w} classes and concatenates. Two
    phrases with the same rhythm produce the same string regardless of pitches.
    """
    DURATION_CLASSES = [
        (0.0,  0.20, "32"),
        (0.20, 0.35, "16"),
        (0.35, 0.65, "8"),
        (0.65, 1.10, "8."),
        (1.10, 1.40, "q"),
        (1.40, 2.10, "q."),
        (2.10, 3.10, "h"),
        (3.10, 5.10, "h."),
        (5.10, 99.0, "w"),
    ]
    def classify(dur: float) -> str:
        for lo, hi, name in DURATION_CLASSES:
            if lo <= dur < hi:
                return name
        return "?"
    sorted_notes = sorted(notes, key=lambda n: n.start_beats)
    return "-".join(classify(n.duration_beats) for n in sorted_notes)
