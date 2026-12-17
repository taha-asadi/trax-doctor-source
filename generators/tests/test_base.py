"""Unit tests for generators.base — including a mock concrete subclass
to verify the dispatch path end-to-end."""

from __future__ import annotations

import tempfile
from pathlib import Path

from generators.tests._common         import check, expect_raises, report_and_exit
from generators.base                  import BaseGenerator
from generators.generation_context    import GenerationContext, KNOWN_GENRES
from generators.output_modes          import NotImplementedYetError, OutputMode
from generators.output_writers        import NoteEvent, TICKS_PER_BEAT


_VALID_GENRE = "progressive_trance" if "progressive_trance" in KNOWN_GENRES else \
               next(iter(KNOWN_GENRES))


class _MockGenerator(BaseGenerator):
    """Concrete subclass that generates a trivial 3-note C-major arpeggio
    per variation. Used solely to exercise the BaseGenerator plumbing."""

    generator_name = "mock_arpeggio"

    def __init__(self, output_dir: Path, **kw):
        super().__init__(**kw)
        self.output_dir = Path(output_dir)

    def generate(self, context):
        results: dict[OutputMode, list[Path]] = {m: [] for m in context.output_modes}
        for i in range(context.variation_count):
            notes = [
                NoteEvent(pitch=60 + j, start_tick=j * TICKS_PER_BEAT,
                          duration_ticks=TICKS_PER_BEAT, velocity=100)
                for j in range(3)
            ]
            written = self._write_outputs(
                notes, context, variation_idx=i,
                output_dir=self.output_dir,
            )
            for mode, path in written.items():
                results[mode].append(path)
        return results


def main():
    print("=" * 78)
    print("BASE GENERATOR TESTS")
    print("=" * 78)

    # ── Construction without Nitonia ──
    g = _MockGenerator(output_dir=Path("/tmp"), load_nitonia=False)
    check("BaseGenerator constructs without nitonia",
          g.nitonia is None and g.kb is not None, "")
    check("generator_name is 'mock_arpeggio'",
          g.generator_name == "mock_arpeggio", "")

    # ── Filename convention ──
    ctx = GenerationContext(
        user_key="G minor", user_bpm=128,
        detected_genre=_VALID_GENRE, section="drop",
        target_role="chord_reharmonizer", variation_count=2,
    )
    fname = g._generate_output_filename(ctx, 0, ext=".mid")
    check("filename uses generator_name + genre + key + bpm + version",
          fname == f"mock_arpeggio_{_VALID_GENRE}_G_minor_128bpm_v1.mid",
          f"-> {fname}")
    fname2 = g._generate_output_filename(ctx, 1, ext=".mid")
    check("variation idx 1 → v2",
          fname2.endswith("_v2.mid"), f"-> {fname2}")

    # ── Filename safe-character sanitization ──
    sani_ctx = GenerationContext(
        user_key="F#m", user_bpm=140,
        detected_genre=_VALID_GENRE, section="drop",
        target_role="bass_line",
    )
    f = g._generate_output_filename(sani_ctx, 0)
    check("F# in key becomes Fm in filename (# stripped as unsafe)",
          "Fm" in f or "F_m" in f, f"-> {f}")

    # ── End-to-end MIDI write ──
    with tempfile.TemporaryDirectory() as d:
        gen = _MockGenerator(output_dir=Path(d), load_nitonia=False)
        ctx = GenerationContext(
            user_key="C major", user_bpm=120,
            detected_genre=_VALID_GENRE, section="drop",
            target_role="chord_reharmonizer", variation_count=3,
            output_modes=[OutputMode.MIDI],
        )
        results = gen.generate(ctx)
        check("MIDI generation returns 3 paths",
              len(results.get(OutputMode.MIDI, [])) == 3,
              f"-> {[p.name for p in results.get(OutputMode.MIDI, [])]}")
        for p in results[OutputMode.MIDI]:
            check(f"file {p.name} exists",
                  p.exists() and p.stat().st_size > 0,
                  f"-> {p.stat().st_size if p.exists() else 0} bytes")

    # ── AUDIO mode raises NotImplementedYetError ──
    with tempfile.TemporaryDirectory() as d:
        gen = _MockGenerator(output_dir=Path(d), load_nitonia=False)
        ctx = GenerationContext(
            user_key="C major", user_bpm=120,
            detected_genre=_VALID_GENRE, section="drop",
            target_role="chord_reharmonizer", variation_count=1,
            output_modes=[OutputMode.AUDIO],
        )
        expect_raises("AUDIO mode through generator raises NotImplementedYetError",
                      NotImplementedYetError, gen.generate, ctx)

    # ── Mixed [MIDI, AUDIO]: MIDI writes successfully, then AUDIO raises ──
    with tempfile.TemporaryDirectory() as d:
        gen = _MockGenerator(output_dir=Path(d), load_nitonia=False)
        ctx = GenerationContext(
            user_key="C major", user_bpm=120,
            detected_genre=_VALID_GENRE, section="drop",
            target_role="chord_reharmonizer", variation_count=1,
            output_modes=[OutputMode.MIDI, OutputMode.AUDIO],
        )
        expect_raises("Mixed modes raise NotImplementedYetError when audio dispatched",
                      NotImplementedYetError, gen.generate, ctx)
        # MIDI file from the first dispatch attempt should still exist
        mid_files = list(Path(d).glob("*.mid"))
        check("MIDI file written before AUDIO raised",
              len(mid_files) >= 1, f"-> {[p.name for p in mid_files]}")

    # ── _supported_modes filtering ──
    ctx = GenerationContext(
        user_key="G minor", user_bpm=128,
        detected_genre=_VALID_GENRE, section="drop",
        target_role="test_role",
        output_modes=[OutputMode.MIDI, OutputMode.AUDIO, OutputMode.ABLETON],
    )
    sup = g._supported_modes(ctx)
    check("_supported_modes returns only [MIDI]",
          sup == [OutputMode.MIDI], f"-> {sup}")

    report_and_exit()


if __name__ == "__main__":
    main()
