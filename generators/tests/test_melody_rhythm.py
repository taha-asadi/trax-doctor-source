"""Unit tests for generators.melody_rhythm."""

from __future__ import annotations

import random
from dataclasses import dataclass

from generators.tests._common      import check, report_and_exit
from generators.melody_rhythm      import (
    GENRE_DENSITY_DEFAULTS, RhythmicEvent,
    density_for_genre, extract_rhythm_from_source,
    generate_genre_rhythm, is_strong_beat, vary_rhythm,
)


@dataclass
class _FakeNote:
    pitch:           int
    start_tick:      int
    duration_ticks:  int
    velocity:        int = 100


def main():
    print("=" * 78)
    print("MELODY RHYTHM TESTS")
    print("=" * 78)

    # ── is_strong_beat ──
    check("beat 0.0 is strong",    is_strong_beat(0.0), "")
    check("beat 2.0 is strong",    is_strong_beat(2.0), "")
    check("beat 1.0 is weak",      not is_strong_beat(1.0), "")
    check("beat 3.0 is weak",      not is_strong_beat(3.0), "")
    check("beat 4.0 (bar 2) is strong", is_strong_beat(4.0), "")
    check("beat 0.5 is weak",      not is_strong_beat(0.5), "")
    check("beat 2.1 within tolerance is strong",
          is_strong_beat(2.1), "")

    # ── extract_rhythm_from_source ──
    notes = [
        _FakeNote(pitch=60, start_tick=0,    duration_ticks=480),
        _FakeNote(pitch=64, start_tick=480,  duration_ticks=480),
        _FakeNote(pitch=67, start_tick=960,  duration_ticks=240),
        _FakeNote(pitch=72, start_tick=1440, duration_ticks=480),
    ]
    sk = extract_rhythm_from_source(notes)
    check("extract returns 4 events",
          len(sk) == 4, f"-> {len(sk)}")
    check("first event beat_offset = 0",
          sk[0].beat_offset == 0.0, f"-> {sk[0]}")
    check("first event duration = 1.0",
          sk[0].duration_beats == 1.0, f"-> {sk[0]}")
    check("first event is strong (beat 0)",
          sk[0].is_strong_beat, "")
    check("second event beat_offset = 1.0",
          sk[1].beat_offset == 1.0, f"-> {sk[1]}")
    check("second event NOT strong (beat 1)",
          not sk[1].is_strong_beat, "")

    # Empty input
    check("empty source returns []",
          extract_rhythm_from_source([]) == [], "")

    # ── generate_genre_rhythm ──
    rng = random.Random(42)
    sk = generate_genre_rhythm(length_bars=4, density="medium",
                                 syncopation=0.2, rng=rng)
    check("genre rhythm produces events",
          len(sk) > 4, f"-> {len(sk)} events")
    check("all events have beat_offset < 16",
          all(e.beat_offset < 16 for e in sk),
          f"-> max beat = {max(e.beat_offset for e in sk) if sk else 0}")
    check("all events are RhythmicEvent",
          all(isinstance(e, RhythmicEvent) for e in sk), "")

    # Sparse density yields fewer events
    rng2 = random.Random(42)
    sparse = generate_genre_rhythm(length_bars=4, density="sparse",
                                     syncopation=0.2, rng=rng2)
    rng3 = random.Random(42)
    dense  = generate_genre_rhythm(length_bars=4, density="dense",
                                     syncopation=0.2, rng=rng3)
    check("dense density > sparse density (event count)",
          len(dense) > len(sparse),
          f"-> dense={len(dense)} sparse={len(sparse)}")

    # ── vary_rhythm ──
    rng4 = random.Random(42)
    orig = generate_genre_rhythm(length_bars=4, density="medium", rng=rng4)
    rng5 = random.Random(99)
    varied = vary_rhythm(orig, variation_intensity=0.5, rng=rng5)
    check("varied rhythm is a list",
          isinstance(varied, list), "")
    # Some events may be dropped — varied size ≤ original size + a few shifted
    check("varied rhythm preserves most events",
          0.5 * len(orig) <= len(varied) <= len(orig) + 2,
          f"-> orig={len(orig)}, varied={len(varied)}")

    # ── density_for_genre ──
    check("density_for_genre('progressive_trance') == 'medium'",
          density_for_genre("progressive_trance") == "medium", "")
    check("density_for_genre('techno') == 'sparse'",
          density_for_genre("techno") == "sparse", "")
    check("density_for_genre('lo-fi_hip_hop') == 'sparse'",
          density_for_genre("lo-fi_hip_hop") == "sparse", "")
    check("density_for_genre(unknown) returns 'medium'",
          density_for_genre("not_a_genre") == "medium", "")

    # ── GENRE_DENSITY_DEFAULTS covers all genres tested above ──
    check("GENRE_DENSITY_DEFAULTS includes at least 19 genres",
          len(GENRE_DENSITY_DEFAULTS) >= 19, f"-> {len(GENRE_DENSITY_DEFAULTS)}")

    report_and_exit()


if __name__ == "__main__":
    main()
