"""Unit tests for generators.source_melody_parser."""

from __future__ import annotations

from generators.tests._common         import check, report_and_exit
from generators.source_melody_parser  import MelodyAnalysis, parse_source_melody
from generators.output_writers        import NoteEvent, TICKS_PER_BEAT


def _make_notes(pitches, *, ticks_per_step=TICKS_PER_BEAT):
    return [
        NoteEvent(
            pitch=p,
            start_tick=i * ticks_per_step,
            duration_ticks=ticks_per_step,
            velocity=100,
        )
        for i, p in enumerate(pitches)
    ]


def main():
    print("=" * 78)
    print("SOURCE MELODY PARSER TESTS")
    print("=" * 78)

    # ── Empty input ──
    a = parse_source_melody([])
    check("empty input returns minimal MelodyAnalysis",
          isinstance(a, MelodyAnalysis) and a.note_count == 0, "")
    check("empty pitch_range = (60, 60)",
          a.pitch_range == (60, 60), "")

    # ── Single note ──
    notes = _make_notes([60])
    a = parse_source_melody(notes)
    check("single note: note_count = 1",
          a.note_count == 1, "")
    check("single note: contour = plateau",
          a.contour_shape == "plateau", f"-> {a.contour_shape}")
    check("single note: motivic_seed = [60]",
          a.motivic_seed == [60], f"-> {a.motivic_seed}")

    # ── Ascending sequence ──
    notes = _make_notes([60, 62, 64, 65, 67, 69, 71, 72])
    a = parse_source_melody(notes)
    check("ascending C scale → contour='ascending'",
          a.contour_shape == "ascending", f"-> {a.contour_shape}")
    check("ascending pitch_range = (60, 72)",
          a.pitch_range == (60, 72), f"-> {a.pitch_range}")
    check("ascending motivic_seed = first 3 pitches",
          a.motivic_seed == [60, 62, 64], "")
    check("ascending note_count = 8",
          a.note_count == 8, "")

    # ── Descending sequence ──
    notes = _make_notes([72, 71, 69, 67, 65, 64, 62, 60])
    a = parse_source_melody(notes)
    check("descending C scale → contour='descending'",
          a.contour_shape == "descending", f"-> {a.contour_shape}")

    # ── Arch (low-high-low) ──
    notes = _make_notes([60, 62, 64, 67, 69, 67, 64, 60])
    a = parse_source_melody(notes)
    check("arch trajectory → contour='arch'",
          a.contour_shape == "arch", f"-> {a.contour_shape}")

    # ── Valley (high-low-high) ──
    notes = _make_notes([72, 67, 64, 60, 62, 67, 71, 72])
    a = parse_source_melody(notes)
    check("valley trajectory → contour='valley'",
          a.contour_shape == "valley", f"-> {a.contour_shape}")

    # ── Plateau (small range) ──
    notes = _make_notes([60, 61, 60, 62, 60, 61, 60, 62])
    a = parse_source_melody(notes)
    check("small-range trajectory → contour='plateau'",
          a.contour_shape == "plateau", f"-> {a.contour_shape}")

    # ── Zigzag (alternating direction) ──
    notes = _make_notes([60, 67, 62, 69, 64, 71, 65, 72])
    a = parse_source_melody(notes)
    check("alternating-direction trajectory recognized",
          a.contour_shape in ("zigzag", "ascending"),
          f"-> {a.contour_shape}")

    # ── Rhythm skeleton built ──
    notes = _make_notes([60, 62, 64, 65])
    a = parse_source_melody(notes)
    check("rhythm_skeleton has 4 events",
          len(a.rhythm_skeleton) == 4, "")
    check("rhythm_skeleton[0] beat_offset = 0",
          a.rhythm_skeleton[0].beat_offset == 0.0, "")
    check("rhythm_skeleton[0] is_strong_beat = True",
          a.rhythm_skeleton[0].is_strong_beat, "")

    # ── Velocity average ──
    notes = [
        NoteEvent(pitch=60, start_tick=0, duration_ticks=TICKS_PER_BEAT, velocity=80),
        NoteEvent(pitch=62, start_tick=TICKS_PER_BEAT, duration_ticks=TICKS_PER_BEAT, velocity=100),
        NoteEvent(pitch=64, start_tick=2*TICKS_PER_BEAT, duration_ticks=TICKS_PER_BEAT, velocity=120),
    ]
    a = parse_source_melody(notes)
    check("average_velocity = (80+100+120)/3 = 100",
          a.average_velocity == 100, f"-> {a.average_velocity}")

    report_and_exit()


if __name__ == "__main__":
    main()
