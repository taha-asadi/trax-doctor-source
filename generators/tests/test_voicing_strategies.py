"""Unit tests for generators.voicing_strategies."""

from __future__ import annotations

from generators.tests._common         import check, report_and_exit
from generators.chord_parser          import parse_chord
from generators.voicing_strategies    import (
    chord_intervals, chord_pitches,
    tight_voicing, spread_voicing, extended_voicing,
    TIGHT_MIDI_LOW, TIGHT_MIDI_HIGH,
    SPREAD_MIDI_LOW, SPREAD_MIDI_HIGH,
    EXT_MIDI_LOW, EXT_MIDI_HIGH,
)


def main():
    print("=" * 78)
    print("VOICING STRATEGIES TESTS")
    print("=" * 78)

    # ── chord_intervals: C major triad ──
    c_maj = parse_chord("C")
    check("C major intervals = [0, 4, 7]",
          chord_intervals(c_maj) == [0, 4, 7], "")

    c_min = parse_chord("Cm")
    check("C minor intervals = [0, 3, 7]",
          chord_intervals(c_min) == [0, 3, 7], "")

    c_maj7 = parse_chord("Cmaj7")
    check("Cmaj7 intervals = [0, 4, 7, 11]",
          chord_intervals(c_maj7) == [0, 4, 7, 11], "")

    c_min9 = parse_chord("Cm9")
    check("Cm9 intervals = [0, 3, 7, 10, 14]",
          chord_intervals(c_min9) == [0, 3, 7, 10, 14], "")

    c_7b5 = parse_chord("C7b5")
    intervals = chord_intervals(c_7b5)
    check("C7b5 intervals include 6 (b5) and 10 (b7)",
          6 in intervals and 10 in intervals and 7 not in intervals,
          f"-> {intervals}")

    # ── chord_pitches: C at octave 4 starts at 60 ──
    pitches = chord_pitches(c_maj, octave=4)
    check("C major @ octave 4 starts at MIDI 60",
          pitches[0] == 60 and pitches == [60, 64, 67], f"-> {pitches}")

    # F#m at octave 4 → F#4 = 66
    pitches = chord_pitches(parse_chord("F#m"), octave=4)
    check("F#m @ octave 4 starts at MIDI 66",
          pitches[0] == 66, f"-> {pitches}")

    # ── tight_voicing: all within one octave near C4 ──
    pitches = tight_voicing(c_min9)
    check("tight_voicing(Cm9) returns sorted list",
          pitches == sorted(pitches), f"-> {pitches}")
    check("tight_voicing pitches in [48, 72] range",
          all(TIGHT_MIDI_LOW <= p <= TIGHT_MIDI_HIGH for p in pitches),
          f"-> {pitches}")
    check("tight_voicing(Cm9) has 5 distinct pitches",
          len(pitches) == 5, f"-> {len(pitches)}")

    # ── spread_voicing: bass note an octave below ──
    pitches = spread_voicing(c_min9)
    check("spread_voicing(Cm9) bass pitch class is C (root)",
          pitches[0] % 12 == 0, f"-> bass={pitches[0]}")
    # Bass note should sit in the bass range (C2–C3, MIDI 36–48 inclusive)
    check("spread_voicing bass pitch in [36, 48] (an octave below middle voicing)",
          36 <= pitches[0] <= 48, f"-> {pitches}")
    check("spread_voicing all pitches in [36, 72] range",
          all(SPREAD_MIDI_LOW <= p <= SPREAD_MIDI_HIGH for p in pitches),
          f"-> {pitches}")

    # ── extended_voicing: spread + color tones ──
    spread = spread_voicing(c_min9)
    ext    = extended_voicing(c_min9)
    check("extended_voicing has >= as many pitches as spread",
          len(ext) >= len(spread),
          f"spread={len(spread)} ext={len(ext)}")
    check("extended_voicing pitches in [36, 84] range",
          all(EXT_MIDI_LOW <= p <= EXT_MIDI_HIGH for p in ext),
          f"-> {ext}")

    # ── Pitches are integers 0–127 ──
    for fn_name, fn in (("tight", tight_voicing),
                        ("spread", spread_voicing),
                        ("extended", extended_voicing)):
        for chord_name in ("C", "Cm", "Cmaj7", "F#m9", "Bbsus4", "Eb7b9", "Dm7b5"):
            spec = parse_chord(chord_name)
            ps   = fn(spec)
            valid = all(isinstance(p, int) and 0 <= p <= 127 for p in ps)
            check(f"{fn_name}({chord_name}) yields valid MIDI pitches",
                  valid, f"-> {ps}" if not valid else "")

    # ── Sorted + deduplicated ──
    for fn_name, fn in (("tight", tight_voicing),
                        ("spread", spread_voicing),
                        ("extended", extended_voicing)):
        ps = fn(parse_chord("Cm9"))
        check(f"{fn_name}(Cm9) is sorted",
              ps == sorted(ps), f"-> {ps}" if ps != sorted(ps) else "")
        check(f"{fn_name}(Cm9) has no duplicates",
              len(ps) == len(set(ps)), "")

    # ── Sus chord — no 3rd ──
    sus4 = parse_chord("Csus4")
    intervals = chord_intervals(sus4)
    check("Csus4 has no 3rd (no 3 or 4 in intervals)",
          3 not in intervals and 4 not in intervals,
          f"-> {intervals}")

    report_and_exit()


if __name__ == "__main__":
    main()
