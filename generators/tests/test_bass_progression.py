"""Unit tests for generators.bass_progression."""

from __future__ import annotations

from generators.tests._common      import check, report_and_exit
from generators.bass_progression   import (
    chord_progression_to_bass_roots,
    parse_roman_to_degree,
    roman_to_bass_note,
)


def main():
    print("=" * 78)
    print("BASS PROGRESSION TESTS")
    print("=" * 78)

    # ── parse_roman_to_degree ──
    cases = [
        ("i",       (1, "")),
        ("ii",      (2, "")),
        ("III",     (3, "")),
        ("iv",      (4, "")),
        ("V",       (5, "")),
        ("vi",      (6, "")),
        ("VII",     (7, "")),
        ("bVII",    (7, "b")),
        ("#iv",     (4, "#")),
        ("VImaj9",  (6, "")),    # extensions stripped
        ("vi°",     (6, "")),
        ("i11",     (1, "")),
    ]
    for roman, expected in cases:
        got = parse_roman_to_degree(roman)
        check(f"parse_roman_to_degree({roman!r:10s})",
              got == expected, f"-> {got} (expected {expected})")

    # Bad inputs
    check("parse_roman_to_degree('not_a_roman') is None",
          parse_roman_to_degree("not_a_roman") is None, "")
    check("parse_roman_to_degree('') is None",
          parse_roman_to_degree("") is None, "")

    # ── roman_to_bass_note (G minor) ──
    g_minor_cases = [
        ("i",    "G"),
        ("II",   "A"),
        ("III",  "Bb"),     # m3 above G
        ("iv",   "C"),
        ("v",    "D"),
        ("VI",   "Eb"),
        ("VII",  "F"),
    ]
    for roman, expected in g_minor_cases:
        got = roman_to_bass_note(roman, "G minor")
        check(f"roman_to_bass_note({roman!r:5s}, 'G minor')",
              got == expected, f"-> {got!r} (expected {expected!r})")

    # ── roman_to_bass_note (C major) ──
    c_major_cases = [
        ("I",   "C"),
        ("ii",  "D"),
        ("iii", "E"),
        ("IV",  "F"),
        ("V",   "G"),
        ("vi",  "A"),
        ("vii", "B"),
    ]
    for roman, expected in c_major_cases:
        got = roman_to_bass_note(roman, "C major")
        check(f"roman_to_bass_note({roman!r:5s}, 'C major')",
              got == expected, f"-> {got!r} (expected {expected!r})")

    # ── Extensions stripped during bass extraction ──
    check("roman_to_bass_note('VImaj9', 'G minor') == 'Eb'",
          roman_to_bass_note("VImaj9", "G minor") == "Eb", "")
    check("roman_to_bass_note('iv11', 'G minor') == 'C'",
          roman_to_bass_note("iv11", "G minor") == "C", "")
    check("roman_to_bass_note('vi°', 'G minor') == 'Eb'",
          roman_to_bass_note("vi°", "G minor") == "Eb", "")

    # ── Alterations (b/#) ──
    check("roman_to_bass_note('bVII', 'C major') == 'Bb'",
          roman_to_bass_note("bVII", "C major") == "Bb",
          f"-> {roman_to_bass_note('bVII', 'C major')}")
    check("roman_to_bass_note('#iv', 'C major') == 'F#'",
          roman_to_bass_note("#iv", "C major") == "F#",
          f"-> {roman_to_bass_note('#iv', 'C major')}")

    # ── Enharmonic spelling convention ──
    check("Minor key uses flats (G minor VI = Eb not D#)",
          roman_to_bass_note("VI", "G minor") == "Eb", "")
    check("Major key uses sharps for non-diatonic (C major #IV = F#)",
          roman_to_bass_note("#iv", "C major") == "F#", "")

    # ── chord_progression_to_bass_roots ──
    check("chord_progression_to_bass_roots('i-VI-VII', 'G minor')",
          chord_progression_to_bass_roots("i-VI-VII", "G minor") == ["G", "Eb", "F"],
          f"-> {chord_progression_to_bass_roots('i-VI-VII', 'G minor')}")

    check("chord_progression_to_bass_roots('VImaj9-i11-VImaj9-i11', 'G minor')",
          chord_progression_to_bass_roots("VImaj9-i11-VImaj9-i11", "G minor")
          == ["Eb", "G", "Eb", "G"],
          f"-> {chord_progression_to_bass_roots('VImaj9-i11-VImaj9-i11', 'G minor')}")

    check("chord_progression_to_bass_roots empty string returns []",
          chord_progression_to_bass_roots("", "G minor") == [], "")

    # Trailing/leading dashes handled
    check("'-i-VI-' handles extra dashes gracefully",
          chord_progression_to_bass_roots("-i-VI-", "G minor") == ["G", "Eb"], "")

    # Unknown chunks fall back to key root
    check("unknown chunk falls back to key root letter",
          chord_progression_to_bass_roots("xx-i", "G minor") == ["G", "G"], "")

    report_and_exit()


if __name__ == "__main__":
    main()
