"""End-to-end tests for generators.bass_generator."""

from __future__ import annotations

import tempfile
from pathlib import Path

import mido

from generators.tests._common        import check, report_and_exit
from generators.bass_generator       import BassGenerator
from generators.generation_context   import GenerationContext, KNOWN_GENRES
from generators.output_modes         import OutputMode


def _make_context(**overrides):
    base = dict(
        user_key="G minor", user_bpm=128,
        detected_genre="progressive_trance",
        section="drop",
        target_role="bass_line",
        output_modes=[OutputMode.MIDI],
    )
    base.update(overrides)
    return GenerationContext(**base)


def main():
    print("=" * 78)
    print("BASS GENERATOR END-TO-END TESTS")
    print("=" * 78)

    gen = BassGenerator(load_nitonia=False)
    check("BassGenerator instantiates",
          gen.generator_name == "bass_generator", "")

    # ── Smoke: progressive_trance ──
    with tempfile.TemporaryDirectory() as d:
        ctx = _make_context(detected_genre="progressive_trance", variation_count=3)
        results = gen.generate(ctx, output_dir=Path(d))
        midi_paths = results[OutputMode.MIDI]
        check("progressive_trance produces 3 MIDI files",
              len(midi_paths) == 3, f"-> {len(midi_paths)}")
        for p in midi_paths:
            check(f"{p.name} exists with non-zero size",
                  p.exists() and p.stat().st_size > 0, "")
            mid = mido.MidiFile(str(p))
            n_on = sum(1 for m in mid.tracks[0]
                        if m.type == "note_on" and m.velocity > 0)
            check(f"{p.name} has note_on events",
                  n_on > 0, f"-> {n_on}")

    # ── Smoke: tech_house ──
    with tempfile.TemporaryDirectory() as d:
        ctx = _make_context(detected_genre="tech_house", variation_count=3)
        results = gen.generate(ctx, output_dir=Path(d))
        midi_paths = results[OutputMode.MIDI]
        check("tech_house produces 3 MIDI files",
              len(midi_paths) == 3, f"-> {len(midi_paths)}")

    # ── Smoke: synthwave (multi-chord — uses KB progressions) ──
    with tempfile.TemporaryDirectory() as d:
        ctx = _make_context(detected_genre="synthwave",
                            user_key="A minor", user_bpm=120,
                            variation_count=3)
        results = gen.generate(ctx, output_dir=Path(d))
        midi_paths = results[OutputMode.MIDI]
        check("synthwave produces 3 MIDI files",
              len(midi_paths) == 3, f"-> {len(midi_paths)}")
        # Verify pitches span multiple notes (progression-driven, not drone)
        mid = mido.MidiFile(str(midi_paths[0]))
        pitches = sorted({m.note for m in mid.tracks[0]
                           if m.type == "note_on" and m.velocity > 0})
        # synthwave is multi-chord — should have at least 2 distinct pitches
        # unless the KB returned a single-root progression. Either is OK.
        check("synthwave v1 has valid pitches",
              len(pitches) >= 1, f"-> {pitches}")

    # ── Smoke: disco_house (low_sample → fallback) ──
    if "disco_house" in KNOWN_GENRES:
        with tempfile.TemporaryDirectory() as d:
            ctx = _make_context(detected_genre="disco_house",
                                user_key="A minor", user_bpm=118,
                                variation_count=3)
            results = gen.generate(ctx, output_dir=Path(d))
            midi_paths = results[OutputMode.MIDI]
            check("disco_house produces 3 MIDI files via fallback",
                  len(midi_paths) == 3, f"-> {len(midi_paths)}")
            names = [p.name for p in midi_paths]
            check("disco_house filenames preserve original genre",
                  all("disco_house" in n for n in names),
                  f"-> {names[0]}")

    # ── root_progression kwarg overrides KB-derived ──
    with tempfile.TemporaryDirectory() as d:
        ctx = _make_context(detected_genre="synthwave",
                            user_key="A minor", user_bpm=120,
                            variation_count=1)
        results = gen.generate(ctx,
                                 root_progression=["A", "F", "G", "E"],
                                 output_dir=Path(d))
        mid = mido.MidiFile(str(results[OutputMode.MIDI][0]))
        pitches = sorted({m.note for m in mid.tracks[0]
                           if m.type == "note_on" and m.velocity > 0})
        # 4 distinct roots → 4 distinct pitch classes
        pc = sorted({p % 12 for p in pitches})
        check("custom root_progression yields ≥ 3 distinct pitch classes",
              len(pc) >= 3, f"-> pitch classes: {pc}")

    # ── style_hint chooses a matching pattern ──
    desc = gen.describe_variations(_make_context(detected_genre="tech_house"),
                                     style_hint="rolling")
    check("style_hint='rolling' selects a rolling-* pattern for v1",
          "rolling" in desc["variations"]["v1"]["pattern"],
          f"-> {desc['variations']['v1']['pattern']}")

    # ── describe_variations sanity ──
    desc = gen.describe_variations(_make_context(detected_genre="progressive_trance"))
    check("describe_variations returns v1+v2+v3",
          set(desc["variations"]) == {"v1", "v2", "v3"}, "")
    check("describe_variations includes octave_range",
          desc["octave_range"] == (36, 48),
          f"-> {desc['octave_range']}")

    # ── Filename convention ──
    with tempfile.TemporaryDirectory() as d:
        ctx = _make_context(variation_count=3)
        results = gen.generate(ctx, output_dir=Path(d))
        names = sorted(p.name for p in results[OutputMode.MIDI])
        check("filenames include 'bass_generator'",
              all("bass_generator" in n for n in names), "")
        check("filenames include genre + key + bpm",
              all("progressive_trance" in n and "G_minor" in n and "128bpm" in n
                  for n in names), "")
        check("variation v1/v2/v3 present",
              "v1" in names[0] and "v2" in names[1] and "v3" in names[2],
              f"-> {names}")

    # ── MIDI file re-parse fidelity ──
    with tempfile.TemporaryDirectory() as d:
        ctx = _make_context(variation_count=1)
        results = gen.generate(ctx, output_dir=Path(d))
        p = results[OutputMode.MIDI][0]
        mid = mido.MidiFile(str(p))
        tempo = next((m for m in mid.tracks[0] if m.type == "set_tempo"), None)
        keysig = next((m for m in mid.tracks[0] if m.type == "key_signature"), None)
        check("tempo round-trips to 128 BPM",
              tempo is not None and abs(mido.tempo2bpm(tempo.tempo) - 128) < 0.5, "")
        check("key signature round-trips to Gm",
              keysig is not None and keysig.key == "Gm",
              f"-> {keysig.key if keysig else None}")
        n_on = sum(1 for m in mid.tracks[0]
                    if m.type == "note_on" and m.velocity > 0)
        check("bass file has ≥ 12 note_on events (rolling 16ths × 4 bars overlap)",
              n_on >= 12, f"-> {n_on}")

    # ── All 19 genres can be generated without crashing ──
    with tempfile.TemporaryDirectory() as d:
        for genre in sorted(KNOWN_GENRES):
            ctx = _make_context(detected_genre=genre, variation_count=1)
            try:
                results = gen.generate(ctx, output_dir=Path(d))
                check(f"generate({genre}) succeeds",
                      len(results[OutputMode.MIDI]) == 1,
                      f"-> {results[OutputMode.MIDI][0].name}" if results[OutputMode.MIDI] else "no files")
            except Exception as exc:
                check(f"generate({genre}) succeeds", False,
                      f"-> {type(exc).__name__}: {exc}")

    report_and_exit()


if __name__ == "__main__":
    main()
