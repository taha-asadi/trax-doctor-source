"""Unit tests for generators.genre_voicing_rules."""

from __future__ import annotations

from generators.tests._common         import check, report_and_exit
from generators.genre_voicing_rules   import (
    GENRE_VOICING_RULES, get_genre_voicing_rules, apply_genre_rules,
)
from generators.generation_context    import KNOWN_GENRES


def main():
    print("=" * 78)
    print("GENRE VOICING RULES TESTS")
    print("=" * 78)

    # ── All 19 known genres have explicit rules ──
    missing = sorted(KNOWN_GENRES - set(GENRE_VOICING_RULES.keys()))
    check("All KNOWN_GENRES have explicit GENRE_VOICING_RULES entries",
          not missing, f"-> missing: {missing}" if missing else "")

    # ── Each rule dict has required keys (after default-merge) ──
    required_keys = {"preferred_extensions", "avoid_3rd_in_bass",
                     "voicing_spread_octaves", "rhythmic_intent"}
    for genre in GENRE_VOICING_RULES:
        rules = get_genre_voicing_rules(genre)
        missing_keys = required_keys - set(rules.keys())
        check(f"{genre:24s} has all required fields",
              not missing_keys, f"-> missing {missing_keys}" if missing_keys else "")

    # ── Unknown genre returns defaults ──
    defaults = get_genre_voicing_rules("not_a_real_genre")
    check("unknown genre returns default rules",
          "preferred_extensions" in defaults and defaults["voicing_spread_octaves"] == 2.0,
          f"-> {defaults}")

    # ── apply_genre_rules: empty input ──
    check("apply_genre_rules([]) returns []",
          apply_genre_rules([], get_genre_voicing_rules("trance")) == [], "")

    # ── avoid_3rd_in_bass is a documented no-op in v1 ──
    # The voicing strategies put the root at the bass by construction.
    # Proper inversion-aware handling lands when chord_pitches gains
    # inversion support in a future phase. For now the rule preference
    # is recorded in GENRE_VOICING_RULES but apply_genre_rules() doesn't
    # transform on it.
    rules = {"avoid_3rd_in_bass": True, "double_root_octave": False}
    result = apply_genre_rules([60, 64, 67], rules)
    check("avoid_3rd_in_bass is no-op for root-position voicings",
          result == [60, 64, 67], f"-> {result}")

    # ── double_root_octave adds a top-octave root ──
    rules2 = {"avoid_3rd_in_bass": False, "double_root_octave": True}
    pitches = [60, 64, 67]   # C major triad
    result  = apply_genre_rules(pitches, rules2)
    # Top pitch should be one octave above 67, with same pc as 60 → 72
    check("double_root_octave adds a top root pitch",
          72 in result, f"-> {result}")

    # ── Genre-specific properties ──
    trance = get_genre_voicing_rules("progressive_trance")
    check("progressive_trance avoid_3rd_in_bass=True",
          trance["avoid_3rd_in_bass"], "")
    check("progressive_trance prefers 7,9,11",
          set(trance["preferred_extensions"]) >= {7, 9, 11}, "")

    synthw = get_genre_voicing_rules("synthwave")
    check("synthwave prefer_sus=True",
          synthw.get("prefer_sus") is True, "")
    check("synthwave rhythmic_intent='sustained'",
          synthw["rhythmic_intent"] == "sustained", "")

    bigroom = get_genre_voicing_rules("big_room_edm")
    check("big_room_edm rhythmic_intent='pumping'",
          bigroom["rhythmic_intent"] == "pumping", "")
    check("big_room_edm voicing_spread_octaves >= 3.0",
          bigroom["voicing_spread_octaves"] >= 3.0, "")

    tech_house = get_genre_voicing_rules("tech_house")
    check("tech_house rhythmic_intent='stab'",
          tech_house["rhythmic_intent"] == "stab", "")

    report_and_exit()


if __name__ == "__main__":
    main()
