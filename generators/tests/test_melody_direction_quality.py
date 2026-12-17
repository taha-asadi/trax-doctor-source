"""MelodyDirection — Phase 2A.1.4 quality / actionability tests.

These tests check that the prose direction has enough specificity to be
useful to a producer — not just that it ran without crashing.
"""

from __future__ import annotations

from generators.tests._common import check, report_and_exit

from generators.generation_context import GenerationContext
from generators.melody_direction   import (
    MelodyDirection, MODE_VARIATION, MODE_REIMAGINE, MODE_NEW,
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
    return [
        NoteEvent(pitch=76, start_tick=0,    duration_ticks=240, velocity=100),
        NoteEvent(pitch=72, start_tick=240,  duration_ticks=240, velocity=100),
        NoteEvent(pitch=69, start_tick=480,  duration_ticks=240, velocity=100),
        NoteEvent(pitch=67, start_tick=720,  duration_ticks=240, velocity=100),
        NoteEvent(pitch=65, start_tick=960,  duration_ticks=480, velocity=100),
    ]


# ── Required fields ───────────────────────────────────────────────────────

def test_all_required_fields_populated():
    print("test_all_required_fields_populated")
    md = MelodyDirection()
    for mode, src in [(MODE_NEW, None),
                       (MODE_VARIATION, _source()),
                       (MODE_REIMAGINE, _source())]:
        r = md.generate_direction(_ctx(), mode=mode, source_melody=src)
        check(f"{mode}: headline non-empty",
              isinstance(r.headline, str) and len(r.headline) >= 20)
        check(f"{mode}: detailed_direction substantial",
              isinstance(r.detailed_direction, str) and len(r.detailed_direction) >= 100)
        check(f"{mode}: key_decisions >= 3 items",
              isinstance(r.key_decisions, list) and len(r.key_decisions) >= 3)
        check(f"{mode}: each key_decision is actionable text",
              all(isinstance(d, str) and len(d) >= 20 for d in r.key_decisions))
        check(f"{mode}: musical_targets non-empty",
              isinstance(r.musical_targets, dict) and len(r.musical_targets) >= 5)
        check(f"{mode}: genre_context non-empty",
              isinstance(r.genre_context, str) and len(r.genre_context) >= 30)


# ── Headline is scannable ──────────────────────────────────────────────────

def test_headline_is_scannable():
    print("\ntest_headline_is_scannable")
    md = MelodyDirection()
    r = md.generate_direction(_ctx(), mode=MODE_NEW, length_bars=4)
    check("headline under 200 chars (scannable in one glance)",
          len(r.headline) < 200, detail=f"len={len(r.headline)}")
    check("headline contains the key",
          "A minor" in r.headline)


# ── Direction is specific, not generic ─────────────────────────────────────

def test_direction_mentions_specific_targets():
    print("\ntest_direction_mentions_specific_targets")
    md = MelodyDirection()
    r = md.generate_direction(_ctx(detected_genre="trance", user_key="F minor"),
                                mode=MODE_NEW, length_bars=4)
    check("genre name in direction or context",
          "trance" in r.detailed_direction or "trance" in r.genre_context)
    check("BPM mentioned",
          "138" in r.detailed_direction or 138 == r.musical_targets["bpm"])
    check("key mentioned in direction",
          "F minor" in r.detailed_direction)


# ── Variation direction speaks to source ───────────────────────────────────

def test_variation_acknowledges_source():
    print("\ntest_variation_acknowledges_source")
    md = MelodyDirection()
    r = md.generate_direction(_ctx(), mode=MODE_VARIATION,
                                source_melody=_source())
    text = (r.detailed_direction + " " + " ".join(r.key_decisions)).lower()
    check("variation references rhythm preservation",
          "rhythm" in text)
    check("variation references reordering or resolution",
          "reorder" in text or "resolution" in text or "invert" in text)
    check("variation references source somewhere",
          "source" in text or "your" in text)


# ── Reimagine direction frames it as fresh material ────────────────────────

def test_reimagine_describes_fresh_material():
    print("\ntest_reimagine_describes_fresh_material")
    md = MelodyDirection()
    r = md.generate_direction(_ctx(), mode=MODE_REIMAGINE,
                                source_melody=_source())
    text = (r.detailed_direction + " " + " ".join(r.key_decisions)).lower()
    check("reimagine talks about new contour or rewriting",
          "rewrite" in text or "new" in text or "fresh" in text or "different" in text)
    check("reimagine still respects register / role",
          "register" in text or "section" in text or "role" in text)


# ── Example phrase is present and references contour ──────────────────────

def test_example_phrase_present():
    print("\ntest_example_phrase_present")
    md = MelodyDirection()
    r = md.generate_direction(_ctx(), mode=MODE_NEW, length_bars=4)
    check("example_phrase populated", r.example_phrase is not None)
    check("example_phrase non-trivial",
          isinstance(r.example_phrase, str) and len(r.example_phrase) >= 30)


# ── Musical targets are numerically valid ─────────────────────────────────

def test_musical_targets_valid():
    print("\ntest_musical_targets_valid")
    md = MelodyDirection()
    r = md.generate_direction(_ctx(), mode=MODE_NEW)
    t = r.musical_targets
    check("chromaticism in [0, 1]",
          0.0 <= t["chromaticism_level"] <= 1.0)
    check("syncopation in [0, 1]",
          0.0 <= t["syncopation"] <= 1.0)
    check("melody_range valid midi",
          0 <= t["melody_range"][0] < t["melody_range"][1] <= 127)
    check("starting_degree in [1, 7]",
          1 <= t["starting_degree"] <= 7)
    check("density valid",
          t["rhythmic_density"] in {"sparse", "medium", "dense"})


# ── Headline differs between modes ─────────────────────────────────────────

def test_headlines_differ_per_mode():
    print("\ntest_headlines_differ_per_mode")
    md = MelodyDirection()
    h_new       = md.generate_direction(_ctx(), mode=MODE_NEW).headline
    h_var       = md.generate_direction(_ctx(), mode=MODE_VARIATION, source_melody=_source()).headline
    h_reimagine = md.generate_direction(_ctx(), mode=MODE_REIMAGINE, source_melody=_source()).headline
    check("new vs variation differ", h_new != h_var)
    check("variation vs reimagine differ", h_var != h_reimagine)
    check("new vs reimagine differ", h_new != h_reimagine)


def main():
    test_all_required_fields_populated()
    test_headline_is_scannable()
    test_direction_mentions_specific_targets()
    test_variation_acknowledges_source()
    test_reimagine_describes_fresh_material()
    test_example_phrase_present()
    test_musical_targets_valid()
    test_headlines_differ_per_mode()
    report_and_exit()


if __name__ == "__main__":
    main()
