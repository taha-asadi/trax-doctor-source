"""MelodyDirection — Phase 2A.1.4 (prose direction) tests."""

from __future__ import annotations

from generators.tests._common import check, expect_raises, report_and_exit

from generators.generation_context import GenerationContext
from generators.melody_direction   import (
    MelodyDirection, MelodyDirectionError, DirectionResponse,
    MODE_VARIATION, MODE_REIMAGINE, MODE_NEW,
)
from generators.output_writers     import NoteEvent


def _ctx(**overrides):
    base = dict(
        user_key="A minor", user_bpm=138,
        detected_genre="progressive_trance", section="drop",
        target_role="melody_alternative", variation_count=1,
    )
    base.update(overrides)
    return GenerationContext(**base)


def _source():
    """A descending A-minor arp source."""
    return [
        NoteEvent(pitch=76, start_tick=0,    duration_ticks=240, velocity=100),
        NoteEvent(pitch=72, start_tick=240,  duration_ticks=240, velocity=100),
        NoteEvent(pitch=69, start_tick=480,  duration_ticks=240, velocity=100),
        NoteEvent(pitch=72, start_tick=720,  duration_ticks=240, velocity=100),
        NoteEvent(pitch=67, start_tick=960,  duration_ticks=240, velocity=100),
        NoteEvent(pitch=65, start_tick=1200, duration_ticks=240, velocity=100),
        NoteEvent(pitch=64, start_tick=1440, duration_ticks=480, velocity=100),
    ]


# ── Mode handling ──────────────────────────────────────────────────────────

def test_new_mode_runs():
    print("test_new_mode_runs")
    md = MelodyDirection()
    r = md.generate_direction(_ctx(), mode=MODE_NEW, length_bars=4)
    check("returns DirectionResponse", isinstance(r, DirectionResponse))
    check("mode = new", r.mode == MODE_NEW)
    check("no source_analysis in new mode", r.source_analysis is None)


def test_variation_runs():
    print("\ntest_variation_runs")
    md = MelodyDirection()
    r = md.generate_direction(_ctx(), mode=MODE_VARIATION, source_melody=_source())
    check("mode = variation", r.mode == MODE_VARIATION)
    check("source_analysis present",
          r.source_analysis is not None)
    check("source_analysis has note_count",
          r.source_analysis["note_count"] == 7)


def test_reimagine_runs():
    print("\ntest_reimagine_runs")
    md = MelodyDirection()
    r = md.generate_direction(_ctx(), mode=MODE_REIMAGINE, source_melody=_source())
    check("mode = reimagine", r.mode == MODE_REIMAGINE)
    check("starting_degree = 5 (reimagine starts on 5th)",
          r.musical_targets["starting_degree"] == 5)


def test_variation_requires_source():
    print("\ntest_variation_requires_source")
    md = MelodyDirection()
    expect_raises("variation without source raises",
                  MelodyDirectionError,
                  md.generate_direction, _ctx(), mode=MODE_VARIATION)


def test_reimagine_requires_source():
    print("\ntest_reimagine_requires_source")
    md = MelodyDirection()
    expect_raises("reimagine without source raises",
                  MelodyDirectionError,
                  md.generate_direction, _ctx(), mode=MODE_REIMAGINE)


def test_unknown_mode_raises():
    print("\ntest_unknown_mode_raises")
    md = MelodyDirection()
    expect_raises("unknown mode raises",
                  MelodyDirectionError,
                  md.generate_direction, _ctx(), mode="garbage")


# ── Pre-computed analysis dict input ───────────────────────────────────────

def test_accepts_precomputed_analysis():
    print("\ntest_accepts_precomputed_analysis")
    md = MelodyDirection()
    analysis_dict = {
        "contour_shape":    "descending",
        "note_count":       12,
        "pitch_range":      [60, 80],
        "average_velocity": 95,
        "motivic_seed":     [69, 67, 65],
        "avg_pitch":        70.0,
        "pitch_trajectory": [76, 74, 72, 69, 67, 65, 64],
    }
    r = md.generate_direction(_ctx(), mode=MODE_VARIATION,
                                source_melody_analysis=analysis_dict)
    check("uses precomputed analysis",
          r.source_analysis["note_count"] == 12)
    check("contour propagated",
          r.source_analysis["contour_shape"] == "descending")


# ── Genre awareness ────────────────────────────────────────────────────────

def test_multiple_genres():
    print("\ntest_multiple_genres")
    md = MelodyDirection()
    genres_to_test = [
        "progressive_trance", "trance", "deep_house",
        "synthwave", "lo-fi_hip_hop", "techno", "future_bass",
    ]
    for g in genres_to_test:
        ctx = _ctx(detected_genre=g)
        r = md.generate_direction(ctx, mode=MODE_NEW, length_bars=4)
        check(f"{g} produces non-empty headline",
              len(r.headline) > 10)
        check(f"{g} mentions genre or key contextually",
              g.replace("_", " ") in r.genre_context or
              ctx.user_key in r.detailed_direction)


# ── Chord progression flows through ────────────────────────────────────────

def test_chord_progression_in_targets():
    print("\ntest_chord_progression_in_targets")
    md = MelodyDirection()
    chord_prog = ["Am", "F", "C", "G"]
    r = md.generate_direction(_ctx(), mode=MODE_NEW,
                                chord_progression=chord_prog, length_bars=4)
    check("chord_progression in targets",
          r.musical_targets.get("chord_progression") == chord_prog)
    check("chord names referenced in detailed_direction",
          all(c in r.detailed_direction for c in chord_prog))


# ── Targets ─────────────────────────────────────────────────────────────────

def test_targets_carry_key_info():
    print("\ntest_targets_carry_key_info")
    md = MelodyDirection()
    r = md.generate_direction(_ctx(user_key="G minor"), mode=MODE_NEW)
    check("key = G minor", r.musical_targets["key"] == "G minor")
    check("key_root = G", r.musical_targets["key_root"] == "G")
    check("mode = minor", r.musical_targets["mode"] == "minor")
    check("starting_note_name = G (root)",
          r.musical_targets["starting_note_name"] == "G")


def test_targets_carry_genre_rules():
    print("\ntest_targets_carry_genre_rules")
    md = MelodyDirection()
    r = md.generate_direction(_ctx(), mode=MODE_NEW)
    for field in ("chromaticism_level", "preferred_contours",
                  "melody_range", "rhythmic_density", "syncopation",
                  "duration_style", "velocity_baseline"):
        check(f"targets has {field}", field in r.musical_targets)


def test_serialization():
    print("\ntest_serialization")
    md = MelodyDirection()
    r = md.generate_direction(_ctx(), mode=MODE_NEW)
    d = r.to_dict()
    check("to_dict is a dict", isinstance(d, dict))
    for k in ("headline", "detailed_direction", "key_decisions",
              "musical_targets", "genre_context", "mode"):
        check(f"to_dict has {k}", k in d)


def main():
    test_new_mode_runs()
    test_variation_runs()
    test_reimagine_runs()
    test_variation_requires_source()
    test_reimagine_requires_source()
    test_unknown_mode_raises()
    test_accepts_precomputed_analysis()
    test_multiple_genres()
    test_chord_progression_in_targets()
    test_targets_carry_key_info()
    test_targets_carry_genre_rules()
    test_serialization()
    report_and_exit()


if __name__ == "__main__":
    main()
