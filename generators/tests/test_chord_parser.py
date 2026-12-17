"""Unit tests for generators.chord_parser."""

from __future__ import annotations

from generators.tests._common  import check, expect_raises, report_and_exit
from generators.chord_parser   import (
    ChordParseError, ChordSpec, parse_chord,
    SEVENTH_DOM, SEVENTH_MAJ, SEVENTH_DIM, SEVENTH_NONE,
    PITCH_CLASS, root_pitch_class,
)


# (notation, expected_root, expected_quality, expected_extensions,
#  expected_seventh_type, expected_alterations, expected_bass)
PARSE_CASES = [
    # Triads
    ("C",        "C",  "maj",  [],     SEVENTH_NONE, {}, None),
    ("Cm",       "C",  "min",  [],     SEVENTH_NONE, {}, None),
    ("Cmin",     "C",  "min",  [],     SEVENTH_NONE, {}, None),
    ("Cmaj",     "C",  "maj",  [],     SEVENTH_NONE, {}, None),
    ("Cdim",     "C",  "dim",  [],     SEVENTH_NONE, {}, None),
    ("C°",       "C",  "dim",  [],     SEVENTH_NONE, {}, None),
    ("Caug",     "C",  "aug",  [],     SEVENTH_NONE, {}, None),
    ("C+",       "C",  "aug",  [],     SEVENTH_NONE, {}, None),
    ("Csus2",    "C",  "sus2", [],     SEVENTH_NONE, {}, None),
    ("Csus4",    "C",  "sus4", [],     SEVENTH_NONE, {}, None),
    ("Csus",     "C",  "sus4", [],     SEVENTH_NONE, {}, None),

    # Accidentals
    ("F#m",      "F#", "min",  [],     SEVENTH_NONE, {}, None),
    ("Bbmaj",    "Bb", "maj",  [],     SEVENTH_NONE, {}, None),
    ("G#min",    "G#", "min",  [],     SEVENTH_NONE, {}, None),

    # Sevenths
    ("Cmaj7",    "C",  "maj",  [7],    SEVENTH_MAJ,  {}, None),
    ("CM7",      "C",  "maj",  [7],    SEVENTH_MAJ,  {}, None),
    ("Cm7",      "C",  "min",  [7],    SEVENTH_DOM,  {}, None),     # min + b7
    ("Cmin7",    "C",  "min",  [7],    SEVENTH_DOM,  {}, None),
    ("C7",       "C",  "maj",  [7],    SEVENTH_DOM,  {}, None),     # dom7 has natural 3rd
    ("Cdim7",    "C",  "dim",  [7],    SEVENTH_DIM,  {}, None),
    ("C°7",      "C",  "dim",  [7],    SEVENTH_DIM,  {}, None),
    ("Cm7b5",    "C",  "min",  [7],    SEVENTH_DOM,  {5: "b"}, None),

    # Extended chords (lower extensions implied)
    ("C9",       "C",  "maj",  [7, 9],          SEVENTH_DOM, {}, None),
    ("Cmaj9",    "C",  "maj",  [7, 9],          SEVENTH_MAJ, {}, None),
    ("Cm9",      "C",  "min",  [7, 9],          SEVENTH_DOM, {}, None),
    ("Cm11",     "C",  "min",  [7, 9, 11],      SEVENTH_DOM, {}, None),
    ("Cmaj11",   "C",  "maj",  [7, 9, 11],      SEVENTH_MAJ, {}, None),
    ("C13",      "C",  "maj",  [7, 9, 11, 13],  SEVENTH_DOM, {}, None),
    ("Cmaj13",   "C",  "maj",  [7, 9, 11, 13],  SEVENTH_MAJ, {}, None),

    # Added 6
    ("C6",       "C",  "maj",  [6],    SEVENTH_NONE, {}, None),
    ("Cm6",      "C",  "min",  [6],    SEVENTH_NONE, {}, None),

    # Altered
    ("C7b5",     "C",  "maj",  [7],          SEVENTH_DOM, {5: "b"}, None),
    ("C7#5",     "C",  "maj",  [7],          SEVENTH_DOM, {5: "#"}, None),
    ("C7b9",     "C",  "maj",  [7],          SEVENTH_DOM, {9: "b"}, None),
    ("C7#9",     "C",  "maj",  [7],          SEVENTH_DOM, {9: "#"}, None),
    ("C7#11",    "C",  "maj",  [7],          SEVENTH_DOM, {11: "#"}, None),

    # Slash chord
    ("C/E",      "C",  "maj",  [],     SEVENTH_NONE, {}, "E"),
    ("Cm9/G",    "C",  "min",  [7, 9], SEVENTH_DOM,  {}, "G"),

    # Whitespace tolerance
    ("  Bbmaj7  ", "Bb", "maj", [7], SEVENTH_MAJ, {}, None),
]


def main():
    print("=" * 78)
    print("CHORD PARSER TESTS")
    print("=" * 78)
    for notation, exp_root, exp_q, exp_ext, exp_7th, exp_alt, exp_bass in PARSE_CASES:
        try:
            got = parse_chord(notation)
        except ChordParseError as exc:
            check(f"parse_chord({notation!r})", False, f"-> raised {exc}")
            continue
        ok = (
            got.root         == exp_root
            and got.quality      == exp_q
            and got.extensions   == exp_ext
            and got.seventh_type == exp_7th
            and got.alterations  == exp_alt
            and got.bass         == exp_bass
        )
        detail = (
            f"-> root={got.root!r} q={got.quality!r} ext={got.extensions} "
            f"7th={got.seventh_type!r} alt={got.alterations} bass={got.bass!r}"
        )
        check(f"parse_chord({notation!r:14s})", ok, detail if not ok else "")

    # ── ChordParseError cases ──
    expect_raises("empty string raises", ChordParseError, parse_chord, "")
    expect_raises("whitespace-only raises", ChordParseError, parse_chord, "   ")
    expect_raises("no root letter raises", ChordParseError, parse_chord, "blip7")
    expect_raises("trailing garbage raises", ChordParseError, parse_chord, "C7xyz")
    expect_raises("bogus extension 14 raises", ChordParseError, parse_chord, "C14")

    # ── ChordSpec.__repr__ smoke ──
    spec = parse_chord("Cm9")
    check("ChordSpec __repr__ mentions root + quality",
          "Cmin" in repr(spec) and "ext=[7, 9]" in repr(spec),
          f"-> {spec!r}")

    # ── PITCH_CLASS / root_pitch_class ──
    check("PITCH_CLASS['C'] == 0",   PITCH_CLASS["C"]  == 0, "")
    check("PITCH_CLASS['Bb'] == 10", PITCH_CLASS["Bb"] == 10, "")
    check("root_pitch_class(parse 'F#m') == 6",
          root_pitch_class(parse_chord("F#m")) == 6, "")

    report_and_exit()


if __name__ == "__main__":
    main()
