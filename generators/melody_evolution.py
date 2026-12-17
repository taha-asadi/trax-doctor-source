"""5-8 bar repetition evolution — Phase 2A.1.4.

For extended phrases (length_bars >= 8), the producer technique of
"repeat bars 1-4 with subtle variation in bars 5-8" creates the right
balance between memorability and progression. This module encodes three
variation rules and applies them to bars 5-8.

The variation rule chosen depends on the variation index (v1/v2/v3) so
each variation differs not just in pitch but in how it evolves its theme.
"""

from __future__ import annotations

import logging
from dataclasses import replace
from typing import Optional

from generators.output_writers import NoteEvent, TICKS_PER_BEAT


logger = logging.getLogger(__name__)


# ── Variation rules ────────────────────────────────────────────────────────

def _ticks_for_bar(bar: int, beats_per_bar: int = 4) -> int:
    return bar * beats_per_bar * TICKS_PER_BEAT


def _shift_events(events: list[NoteEvent], delta_ticks: int) -> list[NoteEvent]:
    return [replace(e, start_tick=e.start_tick + delta_ticks) for e in events]


def _filter_events_in_bar(events: list[NoteEvent], bar: int,
                            beats_per_bar: int = 4) -> tuple[list[NoteEvent], list[NoteEvent]]:
    """Return (events_in_bar, events_elsewhere)."""
    start = _ticks_for_bar(bar, beats_per_bar)
    end   = _ticks_for_bar(bar + 1, beats_per_bar)
    in_bar = [e for e in events if start <= e.start_tick < end]
    elsewhere = [e for e in events if not (start <= e.start_tick < end)]
    return in_bar, elsewhere


def rule_repeat_unchanged(bars_1_to_4: list[NoteEvent], *,
                            beats_per_bar: int = 4) -> list[NoteEvent]:
    """Bars 5-8 are an exact copy of bars 1-4. (Baseline — not a variation,
    but useful for v1 in some genres where exact repetition is desired.)"""
    return _shift_events(bars_1_to_4, 4 * beats_per_bar * TICKS_PER_BEAT)


def rule_swap_bar_8(bars_1_to_4: list[NoteEvent], *,
                      beats_per_bar: int = 4) -> list[NoteEvent]:
    """Bars 5-8 = bars 1-4 shifted, but bar 8 has new content (the last
    bar of the original is replaced with a higher-tension variation).
    The "new content" is bar 4's events shifted up a 4th and rhythmically
    densified by overlaying the existing bar 4 with extra notes a 4th up."""
    copied = _shift_events(bars_1_to_4, 4 * beats_per_bar * TICKS_PER_BEAT)
    bar_8_events, rest = _filter_events_in_bar(copied, bar=7, beats_per_bar=beats_per_bar)
    # Transpose bar 8's pitches up a 4th (5 semitones)
    new_bar_8 = [
        replace(e, pitch=min(127, e.pitch + 5), velocity=min(127, e.velocity + 5))
        for e in bar_8_events
    ]
    return sorted(rest + new_bar_8, key=lambda e: e.start_tick)


def rule_change_resolution(bars_1_to_4: list[NoteEvent], *,
                             beats_per_bar: int = 4) -> list[NoteEvent]:
    """Bars 5-8 = bars 1-4 shifted, but the LAST 2-3 notes are pitched
    differently to lead into the next section. We grab the last 3 events
    in bar 8 and shift their pitches up a step (whole tone)."""
    copied = _shift_events(bars_1_to_4, 4 * beats_per_bar * TICKS_PER_BEAT)
    if not copied:
        return copied
    # The last 3 events get a pitch bump
    n = min(3, len(copied))
    head = copied[:-n]
    tail = [
        replace(e, pitch=min(127, e.pitch + 2))
        for e in copied[-n:]
    ]
    return head + tail


def rule_modify_bar_8_ending(bars_1_to_4: list[NoteEvent], *,
                              beats_per_bar: int = 4) -> list[NoteEvent]:
    """Bars 5-8 = bars 1-4 shifted, but bar 8's last note resolves to root
    one octave higher (a setup for the next section). Detect bar 8's last
    event, pitch-shift it up an octave."""
    copied = _shift_events(bars_1_to_4, 4 * beats_per_bar * TICKS_PER_BEAT)
    if not copied:
        return copied
    last = copied[-1]
    bar_8_start = _ticks_for_bar(7, beats_per_bar)
    if last.start_tick < bar_8_start:
        return copied
    new_last = replace(last,
                        pitch=min(127, last.pitch + 12),
                        velocity=min(127, last.velocity + 10))
    return copied[:-1] + [new_last]


# ── Registry + selection ──────────────────────────────────────────────────

VARIATION_RULES: dict[str, callable] = {
    "swap_bar_8":          rule_swap_bar_8,
    "change_resolution":   rule_change_resolution,
    "modify_bar_8_ending": rule_modify_bar_8_ending,
    "repeat_unchanged":    rule_repeat_unchanged,
}


# Map variation index (0=v1, 1=v2, 2=v3) → variation rule name.
# v1 gets the most musical/subtle rule, v3 the most attention-grabbing.
_DEFAULT_RULE_BY_VARIATION_IDX: dict[int, str] = {
    0: "change_resolution",       # v1 — subtle 3-note resolution change
    1: "modify_bar_8_ending",     # v2 — bar 8 last note up an octave
    2: "swap_bar_8",              # v3 — whole bar 8 transposed for tension
}


def select_variation_rule(variation_index: int) -> str:
    """Each variation index (0/1/2 → v1/v2/v3) gets a different rule for
    textural diversity across the three downloads."""
    return _DEFAULT_RULE_BY_VARIATION_IDX.get(variation_index % 3, "change_resolution")


def apply_5_8_repetition(bars_1_to_4: list[NoteEvent],
                           variation_rule: str = "change_resolution",
                           *, beats_per_bar: int = 4) -> list[NoteEvent]:
    """Concatenate bars 1-4 (original) with bars 5-8 (variation-rule output).
    Returns the full 8-bar event list."""
    rule_fn = VARIATION_RULES.get(variation_rule, rule_change_resolution)
    bars_5_to_8 = rule_fn(bars_1_to_4, beats_per_bar=beats_per_bar)
    return sorted(bars_1_to_4 + bars_5_to_8, key=lambda e: e.start_tick)
