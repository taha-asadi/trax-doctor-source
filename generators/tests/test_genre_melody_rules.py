"""Unit tests for generators.genre_melody_rules."""

from __future__ import annotations

from generators.tests._common        import check, report_and_exit
from generators.genre_melody_rules   import (
    CONTOUR_SHAPES, GENRE_MELODY_RULES, get_genre_melody_rules,
)
from generators.generation_context   import KNOWN_GENRES


_REQUIRED_FIELDS = {
    "chromaticism_level", "preferred_contours", "melody_range",
    "velocity_baseline", "rhythmic_density", "syncopation",
    "duration_style",
}


def main():
    print("=" * 78)
    print("GENRE MELODY RULES TESTS")
    print("=" * 78)

    # ── All KNOWN_GENRES have explicit rules ──
    missing = sorted(KNOWN_GENRES - set(GENRE_MELODY_RULES.keys()))
    check("All KNOWN_GENRES have GENRE_MELODY_RULES entries",
          not missing, f"-> missing {missing}")

    # ── Each genre's merged rules have all required fields ──
    for genre, _ in GENRE_MELODY_RULES.items():
        merged = get_genre_melody_rules(genre)
        missing_fields = _REQUIRED_FIELDS - set(merged.keys())
        check(f"{genre:24s} has all required fields",
              not missing_fields,
              f"-> missing {missing_fields}" if missing_fields else "")

        # chromaticism_level in [0, 1]
        c = merged["chromaticism_level"]
        check(f"{genre:24s} chromaticism in [0, 1]",
              0.0 <= c <= 1.0, f"-> {c}")

        # melody_range is valid (low, high)
        lo, hi = merged["melody_range"]
        check(f"{genre:24s} melody_range valid MIDI bounds",
              0 <= lo < hi <= 127, f"-> ({lo}, {hi})")

        # velocity_baseline in [1, 127]
        v = merged["velocity_baseline"]
        check(f"{genre:24s} velocity_baseline in [1, 127]",
              1 <= v <= 127, f"-> {v}")

        # rhythmic_density valid
        check(f"{genre:24s} rhythmic_density valid",
              merged["rhythmic_density"] in {"sparse", "medium", "dense"},
              f"-> {merged['rhythmic_density']}")

        # All preferred_contours keys exist in CONTOUR_SHAPES
        for shape_name in merged["preferred_contours"]:
            check(f"{genre:24s} preferred contour '{shape_name}' exists",
                  shape_name in CONTOUR_SHAPES,
                  f"-> unknown: {shape_name}")

    # ── Unknown genre returns defaults ──
    defaults = get_genre_melody_rules("not_a_genre")
    check("Unknown genre returns default rules with all fields",
          all(f in defaults for f in _REQUIRED_FIELDS),
          f"-> {sorted(defaults)}")

    # ── Genre-specific sanity ──
    pt = get_genre_melody_rules("progressive_trance")
    check("progressive_trance prefers 'ascending_with_resolution' or 'arch'",
          any(s in pt["preferred_contours"] for s in ("ascending_with_resolution", "arch")),
          f"-> {pt['preferred_contours']}")

    lofi = get_genre_melody_rules("lo-fi_hip_hop")
    check("lo-fi_hip_hop has high chromaticism (>= 0.3)",
          lofi["chromaticism_level"] >= 0.3,
          f"-> {lofi['chromaticism_level']}")

    techno = get_genre_melody_rules("techno")
    check("techno has sparse rhythmic_density",
          techno["rhythmic_density"] == "sparse",
          f"-> {techno['rhythmic_density']}")

    big_room = get_genre_melody_rules("big_room_edm")
    check("big_room_edm has high velocity_baseline (>= 105)",
          big_room["velocity_baseline"] >= 105,
          f"-> {big_room['velocity_baseline']}")

    report_and_exit()


if __name__ == "__main__":
    main()
