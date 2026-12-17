"""Unit tests for generators.harmonic_respect."""

from __future__ import annotations

from generators.tests._common      import check, report_and_exit
from generators.harmonic_respect   import (
    SCALE_INTERVALS_BY_MODE,
    chord_tones_pc, genre_chromaticism_level, is_chord_tone,
    is_strong_beat, parse_key_string, scale_pcs,
    select_pitch_for_beat,
)


def main():
    print("=" * 78)
    print("HARMONIC RESPECT TESTS")
    print("=" * 78)

    # ── chord_tones_pc ──
    pcs = chord_tones_pc("Cmaj7")
    check("Cmaj7 pitch classes = {0, 4, 7, 11}",
          pcs == {0, 4, 7, 11}, f"-> {pcs}")

    pcs = chord_tones_pc("Am")
    check("Am pitch classes = {9, 0, 4}",
          pcs == {9, 0, 4}, f"-> {pcs}")

    pcs = chord_tones_pc("Cm9")
    check("Cm9 pitch classes include 0, 3, 7, 10, 2",
          {0, 3, 7, 10, 2}.issubset(pcs), f"-> {pcs}")

    # ── is_chord_tone ──
    check("MIDI 60 (C) is a chord tone of Cmaj7",
          is_chord_tone(60, {0, 4, 7, 11}), "")
    check("MIDI 62 (D) is NOT a chord tone of Cmaj7",
          not is_chord_tone(62, {0, 4, 7, 11}), "")
    check("MIDI 76 (E5) IS a chord tone of Cmaj7 (octave-equivalent)",
          is_chord_tone(76, {0, 4, 7, 11}), "")

    # ── is_strong_beat ──
    check("beat 0 strong",      is_strong_beat(0.0), "")
    check("beat 2 strong",      is_strong_beat(2.0), "")
    check("beat 1 weak",        not is_strong_beat(1.0), "")
    check("beat 4 (bar 2 downbeat) strong",
          is_strong_beat(4.0), "")

    # ── genre_chromaticism_level ──
    check("trance chromaticism low (< 0.1)",
          genre_chromaticism_level("trance") < 0.1,
          f"-> {genre_chromaticism_level('trance')}")
    check("lo-fi_hip_hop chromaticism high (>= 0.3)",
          genre_chromaticism_level("lo-fi_hip_hop") >= 0.3,
          f"-> {genre_chromaticism_level('lo-fi_hip_hop')}")
    check("unknown genre returns default 0.10",
          abs(genre_chromaticism_level("not_a_genre") - 0.10) < 0.01, "")

    # ── parse_key_string ──
    root, mode, scale = parse_key_string("G minor")
    check("G minor parses to G + minor + minor scale",
          root == "G" and mode == "minor"
          and scale == SCALE_INTERVALS_BY_MODE["minor"],
          f"-> root={root}, mode={mode}, scale={scale}")

    root, mode, scale = parse_key_string("C major")
    check("C major parses to C + major + major scale",
          root == "C" and mode == "major"
          and scale == SCALE_INTERVALS_BY_MODE["major"],
          f"-> root={root}, mode={mode}, scale={scale}")

    root, mode, scale = parse_key_string("F#m")
    check("'F#m' parses to F# + minor",
          root == "F#" and mode == "minor", f"-> {root}/{mode}")

    # ── scale_pcs ──
    g_min = scale_pcs("G", "minor")
    check("G minor scale pcs = {7, 9, 10, 0, 2, 3, 5}",
          g_min == {7, 9, 10, 0, 2, 3, 5}, f"-> {g_min}")

    c_maj = scale_pcs("C", "major")
    check("C major scale pcs = {0, 2, 4, 5, 7, 9, 11}",
          c_maj == {0, 2, 4, 5, 7, 9, 11}, f"-> {c_maj}")

    # ── select_pitch_for_beat ──
    # Chord context: Cmaj7. Scale: C major.
    cmaj7 = {0, 4, 7, 11}
    cmaj_scale = {0, 2, 4, 5, 7, 9, 11}

    # Strong beat, candidate is chord tone — keep
    out = select_pitch_for_beat(
        candidate_pitch=64,            # E (chord tone)
        scale_pcs=cmaj_scale, chord_pcs=cmaj7,
        is_strong=True, chromaticism=0.1,
    )
    check("strong beat + chord tone → unchanged",
          out == 64, f"-> {out}")

    # Non-scale pitch on weak beat — snap to scale
    out = select_pitch_for_beat(
        candidate_pitch=63,            # Eb (not in C major scale)
        scale_pcs=cmaj_scale, chord_pcs=cmaj7,
        is_strong=False, chromaticism=0.1,
    )
    check("non-scale weak beat low-chromaticism → snapped to scale",
          out in {62, 64}, f"-> {out}")

    # High-chromaticism genre keeps the chromatic tone
    out = select_pitch_for_beat(
        candidate_pitch=63,
        scale_pcs=cmaj_scale, chord_pcs=cmaj7,
        is_strong=False, chromaticism=0.5,
    )
    check("non-scale weak beat HIGH chromaticism → may keep chromatic",
          out in {62, 63, 64}, f"-> {out}")

    report_and_exit()


if __name__ == "__main__":
    main()
