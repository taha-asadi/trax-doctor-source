"""Unit tests for generators.generation_context."""

from __future__ import annotations

from generators.tests._common         import check, expect_raises, report_and_exit
from generators.generation_context    import (
    GenerationContext, KNOWN_GENRES, KNOWN_SECTIONS,
)
from generators.output_modes          import OutputMode


# Pick a genre we know is in the manifest for the happy-path test.
# Fall back to any known genre if "progressive_trance" isn't there.
_VALID_GENRE = "progressive_trance" if "progressive_trance" in KNOWN_GENRES else \
               next(iter(KNOWN_GENRES), "progressive_trance")


def main():
    print("=" * 78)
    print("GENERATION CONTEXT TESTS")
    print(f"(known genres loaded from manifest: {len(KNOWN_GENRES)})")
    print("=" * 78)

    # ── Happy path ──
    ctx = GenerationContext(
        user_key="G minor",
        user_bpm=128,
        detected_genre=_VALID_GENRE,
        section="drop",
        target_role="chord_reharmonizer",
    )
    check("happy-path construction", ctx.user_bpm == 128, "")
    check("default variation_count is 3", ctx.variation_count == 3, "")
    check("default output_modes is [MIDI]",
          ctx.output_modes == [OutputMode.MIDI], "")

    # output_modes coerces string values to enum
    ctx2 = GenerationContext(
        user_key="C major", user_bpm=120,
        detected_genre=_VALID_GENRE, section="build",
        target_role="bass_line",
        output_modes=["midi"],
    )
    check("output_modes coerces 'midi' string to OutputMode",
          ctx2.output_modes == [OutputMode.MIDI], "")

    # Various key formats
    for k in ("G minor", "C major", "F#m", "Bb", "G#min", "Db", "Cmaj"):
        try:
            GenerationContext(user_key=k, user_bpm=128,
                              detected_genre=_VALID_GENRE, section="drop",
                              target_role="test_role")
            check(f"key {k!r} accepted", True, "")
        except ValueError as exc:
            check(f"key {k!r} accepted", False, f"-> {exc}")

    # ── Validation failures ──
    expect_raises("invalid genre raises ValueError",
                  ValueError, GenerationContext,
                  user_key="G minor", user_bpm=128,
                  detected_genre="not_a_real_genre",
                  section="drop", target_role="test_role")

    expect_raises("invalid key raises ValueError",
                  ValueError, GenerationContext,
                  user_key="not_a_key", user_bpm=128,
                  detected_genre=_VALID_GENRE,
                  section="drop", target_role="test_role")

    expect_raises("invalid section raises ValueError",
                  ValueError, GenerationContext,
                  user_key="G minor", user_bpm=128,
                  detected_genre=_VALID_GENRE,
                  section="not_a_section", target_role="test_role")

    expect_raises("BPM 30 (below 40) raises ValueError",
                  ValueError, GenerationContext,
                  user_key="G minor", user_bpm=30,
                  detected_genre=_VALID_GENRE,
                  section="drop", target_role="test_role")

    expect_raises("BPM 250 (above 220) raises ValueError",
                  ValueError, GenerationContext,
                  user_key="G minor", user_bpm=250,
                  detected_genre=_VALID_GENRE,
                  section="drop", target_role="test_role")

    expect_raises("variation_count 0 raises ValueError",
                  ValueError, GenerationContext,
                  user_key="G minor", user_bpm=128,
                  detected_genre=_VALID_GENRE,
                  section="drop", target_role="test_role",
                  variation_count=0)

    expect_raises("variation_count 11 raises ValueError",
                  ValueError, GenerationContext,
                  user_key="G minor", user_bpm=128,
                  detected_genre=_VALID_GENRE,
                  section="drop", target_role="test_role",
                  variation_count=11)

    expect_raises("invalid target_role raises ValueError",
                  ValueError, GenerationContext,
                  user_key="G minor", user_bpm=128,
                  detected_genre=_VALID_GENRE,
                  section="drop", target_role="HasUppercase")

    expect_raises("empty output_modes raises ValueError",
                  ValueError, GenerationContext,
                  user_key="G minor", user_bpm=128,
                  detected_genre=_VALID_GENRE,
                  section="drop", target_role="test_role",
                  output_modes=[])

    expect_raises("invalid output_mode string raises ValueError",
                  ValueError, GenerationContext,
                  user_key="G minor", user_bpm=128,
                  detected_genre=_VALID_GENRE,
                  section="drop", target_role="test_role",
                  output_modes=["not_a_mode"])

    # ── KNOWN_GENRES + KNOWN_SECTIONS surface ──
    check("KNOWN_GENRES is non-empty",
          len(KNOWN_GENRES) >= 19, f"-> {len(KNOWN_GENRES)}")
    check("KNOWN_SECTIONS includes drop/build/breakdown",
          {"drop", "build", "breakdown"}.issubset(KNOWN_SECTIONS), "")

    report_and_exit()


if __name__ == "__main__":
    main()
