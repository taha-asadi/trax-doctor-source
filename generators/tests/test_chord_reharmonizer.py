"""End-to-end tests for generators.chord_reharmonizer."""

from __future__ import annotations

import tempfile
from pathlib import Path

import mido

from generators.tests._common         import check, expect_raises, report_and_exit
from generators.chord_parser          import ChordParseError
from generators.chord_reharmonizer    import ChordReharmonizer
from generators.generation_context    import GenerationContext, KNOWN_GENRES
from generators.output_modes          import OutputMode


_VALID_GENRE = "progressive_trance" if "progressive_trance" in KNOWN_GENRES else \
               next(iter(KNOWN_GENRES))


def _make_context(**overrides):
    base = dict(
        user_key="G minor", user_bpm=128,
        detected_genre=_VALID_GENRE, section="breakdown",
        target_role="chord_reharmonizer",
        output_modes=[OutputMode.MIDI],
    )
    base.update(overrides)
    return GenerationContext(**base)


def main():
    print("=" * 78)
    print("CHORD REHARMONIZER END-TO-END TESTS")
    print("=" * 78)

    # ── Construction ──
    gen = ChordReharmonizer(load_nitonia=False)
    check("ChordReharmonizer instantiates",
          gen.generator_name == "chord_reharmonizer", "")

    # ── describe_voicings smoke ──
    desc = gen.describe_voicings("Cmin9", genre=_VALID_GENRE)
    check("describe_voicings returns dict with 3 voicings",
          set(desc["voicings"].keys()) == {"tight", "spread", "extended"},
          f"-> {list(desc['voicings'].keys())}")
    for label, pitches in desc["voicings"].items():
        check(f"{label} voicing has ≥3 pitches",
              len(pitches) >= 3, f"-> {pitches}")

    # ── Full generation produces 3 MIDI files ──
    with tempfile.TemporaryDirectory() as d:
        ctx = _make_context(variation_count=3)
        results = gen.generate(ctx, target_chord="Cmin9", output_dir=Path(d))
        midi_paths = results[OutputMode.MIDI]
        check("generate produces 3 MIDI files",
              len(midi_paths) == 3, f"-> {len(midi_paths)}")
        for p in midi_paths:
            check(f"{p.name} exists with non-zero size",
                  p.exists() and p.stat().st_size > 0,
                  f"-> {p.stat().st_size if p.exists() else 0} bytes")

        # All 3 files round-trip through mido
        for p in midi_paths:
            mid = mido.MidiFile(str(p))
            n_on = sum(1 for m in mid.tracks[0] if m.type == "note_on" and m.velocity > 0)
            check(f"{p.name} note_on count > 0",
                  n_on > 0, f"-> {n_on}")
            tempo_msg = next((m for m in mid.tracks[0] if m.type == "set_tempo"), None)
            check(f"{p.name} has tempo meta",
                  tempo_msg is not None and
                  abs(mido.tempo2bpm(tempo_msg.tempo) - 128) < 0.5,
                  f"-> {tempo_msg}")

    # ── Filenames follow convention ──
    with tempfile.TemporaryDirectory() as d:
        ctx = _make_context(variation_count=3)
        results = gen.generate(ctx, target_chord="Cmin9", output_dir=Path(d))
        names = sorted(p.name for p in results[OutputMode.MIDI])
        check("filenames include 'chord_reharmonizer'",
              all("chord_reharmonizer" in n for n in names), f"-> {names}")
        check("filenames include genre and key",
              all(_VALID_GENRE in n and "G_minor" in n for n in names), "")
        check("filenames v1/v2/v3 present",
              "v1" in names[0] and "v2" in names[1] and "v3" in names[2],
              f"-> {names}")

    # ── ChordParseError propagates ──
    with tempfile.TemporaryDirectory() as d:
        ctx = _make_context()
        expect_raises("generate with bad chord raises ChordParseError",
                      ChordParseError, gen.generate, ctx,
                      target_chord="not_a_chord", output_dir=Path(d))

    # ── variation_count < 3 produces fewer files ──
    with tempfile.TemporaryDirectory() as d:
        ctx = _make_context(variation_count=1)
        results = gen.generate(ctx, target_chord="Cmin9", output_dir=Path(d))
        check("variation_count=1 produces 1 file",
              len(results[OutputMode.MIDI]) == 1,
              f"-> {len(results[OutputMode.MIDI])}")

    # ── Cross-genre case: low_sample genre uses fallback for rules ──
    # disco_house is low_sample — generator should fall back internally
    # (still produces valid MIDI; filename uses the original genre)
    if "disco_house" in KNOWN_GENRES:
        with tempfile.TemporaryDirectory() as d:
            ctx = _make_context(detected_genre="disco_house")
            results = gen.generate(ctx, target_chord="Am7", output_dir=Path(d))
            check("disco_house (low_sample) generation succeeds via fallback",
                  len(results[OutputMode.MIDI]) == 3,
                  f"-> {len(results[OutputMode.MIDI])}")
            names = [p.name for p in results[OutputMode.MIDI]]
            check("disco_house filenames preserve original genre",
                  all("disco_house" in n for n in names),
                  f"-> {names[0]}")

    # ── Multiple chord notations work ──
    test_chords = ["C", "Am", "Bbmaj7", "F#m7", "Csus4", "G7b9", "Cdim7", "C/E"]
    with tempfile.TemporaryDirectory() as d:
        ctx = _make_context(variation_count=1)
        for chord in test_chords:
            results = gen.generate(ctx, target_chord=chord, output_dir=Path(d))
            check(f"generate({chord!r}) succeeds",
                  len(results[OutputMode.MIDI]) == 1,
                  f"-> {results[OutputMode.MIDI][0].name}")

    report_and_exit()


if __name__ == "__main__":
    main()
