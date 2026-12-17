"""Unit tests for generators.melody_evolution."""

from __future__ import annotations

from generators.tests._common      import check, report_and_exit
from generators.melody_evolution   import (
    VARIATION_RULES, apply_5_8_repetition,
    rule_change_resolution, rule_modify_bar_8_ending, rule_swap_bar_8,
    rule_repeat_unchanged, select_variation_rule,
)
from generators.output_writers     import NoteEvent, TICKS_PER_BEAT


def _make_bars_1_to_4() -> list[NoteEvent]:
    """4 bars of quarter notes ascending C-D-E-F-G-A-B-C, 16 notes total."""
    pitches = [60, 62, 64, 65, 67, 69, 71, 72] * 2
    out = []
    for i, p in enumerate(pitches):
        out.append(NoteEvent(
            pitch=p,
            start_tick=i * TICKS_PER_BEAT,
            duration_ticks=TICKS_PER_BEAT,
            velocity=100,
        ))
    return out


def main():
    print("=" * 78)
    print("MELODY EVOLUTION TESTS")
    print("=" * 78)

    # ── VARIATION_RULES registry ──
    expected_rules = {"swap_bar_8", "change_resolution", "modify_bar_8_ending",
                      "repeat_unchanged"}
    check("VARIATION_RULES has all 4 named rules",
          set(VARIATION_RULES.keys()) == expected_rules,
          f"-> {sorted(VARIATION_RULES.keys())}")

    # ── select_variation_rule maps v1/v2/v3 to different rules ──
    rules_selected = [select_variation_rule(i) for i in range(3)]
    check("variation indices 0,1,2 select 3 distinct rules",
          len(set(rules_selected)) == 3, f"-> {rules_selected}")

    # ── rule_repeat_unchanged ──
    bars14 = _make_bars_1_to_4()
    bars58 = rule_repeat_unchanged(bars14)
    check("repeat_unchanged: same number of events",
          len(bars58) == len(bars14), f"-> {len(bars58)} vs {len(bars14)}")
    check("repeat_unchanged: first bar 5 pitch matches first bar 1 pitch",
          bars58[0].pitch == bars14[0].pitch, "")
    check("repeat_unchanged: events shifted by 4 bars in ticks",
          bars58[0].start_tick == bars14[0].start_tick + 4 * 4 * TICKS_PER_BEAT, "")

    # ── rule_swap_bar_8: bar 8 has higher pitches ──
    bars58 = rule_swap_bar_8(bars14)
    # bar 8 (index 7 from start of bars 5-8 = indices 12-15 from start of bars14)
    # Actually bars58 is shifted, so bar 8 in bars58 corresponds to bar 4 in original
    # Find events in bar 8 of bars58 (bar 7 zero-indexed = ticks 28*TPB to 32*TPB)
    bar_8_start = 7 * 4 * TICKS_PER_BEAT
    bar_8_end   = 8 * 4 * TICKS_PER_BEAT
    bar_8_events = [e for e in bars58 if bar_8_start <= e.start_tick < bar_8_end]
    # The original bar 4 events for comparison (bar 3 zero-indexed)
    bar_4_orig = [e for e in bars14 if 12 * TICKS_PER_BEAT <= e.start_tick < 16 * TICKS_PER_BEAT]
    check("swap_bar_8: bar 8 has same number of events as bar 4 source",
          len(bar_8_events) == len(bar_4_orig), "")
    if bar_8_events and bar_4_orig:
        check("swap_bar_8: bar 8 pitches are HIGHER than original bar 4",
              bar_8_events[0].pitch == bar_4_orig[0].pitch + 5,
              f"-> {bar_8_events[0].pitch} vs {bar_4_orig[0].pitch + 5}")

    # ── rule_change_resolution: last 3 notes pitched up ──
    bars58 = rule_change_resolution(bars14)
    # Last 3 events
    last_3 = bars58[-3:]
    orig_last_3 = bars14[-3:]
    pitch_diffs = [r.pitch - o.pitch for r, o in zip(last_3, orig_last_3)]
    check("change_resolution: last 3 notes pitched up by 2 semitones",
          pitch_diffs == [2, 2, 2], f"-> {pitch_diffs}")

    # ── rule_modify_bar_8_ending: last note up an octave ──
    bars58 = rule_modify_bar_8_ending(bars14)
    check("modify_bar_8_ending: final pitch is original + 12",
          bars58[-1].pitch == bars14[-1].pitch + 12,
          f"-> {bars58[-1].pitch} vs {bars14[-1].pitch + 12}")

    # ── apply_5_8_repetition produces 8-bar sequence ──
    full = apply_5_8_repetition(bars14, "change_resolution")
    check("apply_5_8_repetition returns 2x the events",
          len(full) == 2 * len(bars14),
          f"-> {len(full)} vs {2 * len(bars14)}")
    check("apply_5_8_repetition keeps bars 1-4 intact",
          full[:len(bars14)] == bars14, "")

    # ── Empty input handling ──
    check("rule on empty list returns []",
          rule_change_resolution([]) == [], "")

    report_and_exit()


if __name__ == "__main__":
    main()
