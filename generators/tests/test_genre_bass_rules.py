"""Unit tests for generators.genre_bass_rules."""

from __future__ import annotations

from generators.tests._common      import check, report_and_exit
from generators.genre_bass_rules   import (
    GENRE_BASS_RULES, SINGLE_ROOT_DRONE_GENRES,
    get_genre_bass_rules, is_single_root_drone,
)
from generators.bass_patterns      import PATTERN_LIBRARY
from generators.generation_context import KNOWN_GENRES


_REQUIRED_FIELDS = {
    "primary_pattern", "alternative_pattern", "variation_pattern",
    "octave_range", "velocity_dynamics", "duration_style",
    "octave_jump_frequency",
}


def main():
    print("=" * 78)
    print("GENRE BASS RULES TESTS")
    print("=" * 78)

    # ── Every KNOWN_GENRES bucket has explicit rules ──
    missing = sorted(KNOWN_GENRES - set(GENRE_BASS_RULES.keys()))
    check("All KNOWN_GENRES have explicit GENRE_BASS_RULES entries",
          not missing, f"-> missing: {missing}" if missing else "")

    # ── Each rule dict has required fields ──
    for genre, rules in GENRE_BASS_RULES.items():
        merged = get_genre_bass_rules(genre)
        missing_fields = _REQUIRED_FIELDS - set(merged.keys())
        check(f"{genre:24s} has all required fields",
              not missing_fields,
              f"-> missing {missing_fields}" if missing_fields else "")

        # All pattern references resolve in PATTERN_LIBRARY
        for slot in ("primary_pattern", "alternative_pattern", "variation_pattern"):
            pattern_name = merged[slot]
            check(f"{genre:24s} {slot:24s} → '{pattern_name}' exists in PATTERN_LIBRARY",
                  pattern_name in PATTERN_LIBRARY,
                  f"-> not in library: {pattern_name!r}")

        # octave_range is a (low, high) tuple within MIDI bounds
        lo, hi = merged["octave_range"]
        check(f"{genre:24s} octave_range valid",
              isinstance(lo, int) and isinstance(hi, int) and 0 <= lo < hi <= 127,
              f"-> ({lo}, {hi})")

        # velocity_dynamics has at least downbeat/offbeat
        dyn = merged["velocity_dynamics"]
        check(f"{genre:24s} velocity_dynamics has downbeat+offbeat",
              "downbeat" in dyn and "offbeat" in dyn,
              f"-> {dyn}")

    # ── Unknown genre returns defaults ──
    defaults = get_genre_bass_rules("not_a_real_genre")
    check("Unknown genre returns default rules with required fields",
          all(f in defaults for f in _REQUIRED_FIELDS),
          f"-> {sorted(defaults)}")

    # ── SINGLE_ROOT_DRONE_GENRES sanity ──
    check("trance is a single-root-drone genre",
          is_single_root_drone("trance"), "")
    check("synthwave is NOT a single-root-drone genre",
          not is_single_root_drone("synthwave"), "")

    # All drone genres are in KNOWN_GENRES
    unknown_drones = SINGLE_ROOT_DRONE_GENRES - KNOWN_GENRES
    check("All SINGLE_ROOT_DRONE_GENRES are recognized",
          not unknown_drones,
          f"-> unknown: {unknown_drones}" if unknown_drones else "")

    # ── Pattern selection makes musical sense ──
    pt = get_genre_bass_rules("progressive_trance")
    check("progressive_trance primary is offbeat_16ths",
          pt["primary_pattern"] == "offbeat_16ths", "")
    check("progressive_trance octave_range is C2–C3",
          pt["octave_range"] == (36, 48), f"-> {pt['octave_range']}")

    tech_house = get_genre_bass_rules("tech_house")
    check("tech_house primary is offbeat_8ths",
          tech_house["primary_pattern"] == "offbeat_8ths", "")

    big_room = get_genre_bass_rules("big_room_edm")
    check("big_room_edm primary is sidechain_sustained",
          big_room["primary_pattern"] == "sidechain_sustained", "")
    check("big_room_edm octave_range is sub (C1-C2)",
          big_room["octave_range"] == (24, 36), f"-> {big_room['octave_range']}")

    synthwave = get_genre_bass_rules("synthwave")
    check("synthwave primary is walking_8ths",
          synthwave["primary_pattern"] == "walking_8ths", "")

    report_and_exit()


if __name__ == "__main__":
    main()
