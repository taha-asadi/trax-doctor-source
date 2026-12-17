"""Comparison narrative templates — Phase 2A.2 tests."""

from __future__ import annotations

from tests._common import check, report_and_exit

from analysis.comparison_narratives import (
    insight_for, suggestion_for,
)
from analysis.reference_comparison import (
    POSITION_WITHIN, POSITION_BELOW, POSITION_ABOVE,
    POSITION_X_LOW, POSITION_X_HIGH,
)


def test_insight_within_range():
    print("test_insight_within_range")
    msg = insight_for(
        "bass_syncopation", "Bass Syncopation",
        position=POSITION_WITHIN,
        user_value=0.6, p25=0.5, p50=0.65, p75=0.8,
        genre="progressive_trance",
    )
    check("within_range insight non-empty",
          isinstance(msg, str) and len(msg) > 20)
    check("mentions user value",
          "0.6" in msg)
    check("mentions p25-p75 range",
          "0.5" in msg and "0.8" in msg)


def test_insight_below_range_suggests_action():
    print("\ntest_insight_below_range_suggests_action")
    sugg = suggestion_for(
        "bass_syncopation", "Bass Syncopation",
        position=POSITION_BELOW,
        user_value=0.2, p25=0.55, p50=0.7, p75=0.85,
        genre="progressive_trance",
    )
    check("below_range produces suggestion",
          sugg is not None and len(sugg) > 20)
    check("suggestion mentions offbeat or 16th",
          "offbeat" in sugg.lower() or "16th" in sugg.lower())


def test_insight_within_range_has_no_suggestion():
    print("\ntest_insight_within_range_has_no_suggestion")
    sugg = suggestion_for(
        "bass_syncopation", "Bass Syncopation",
        position=POSITION_WITHIN,
        user_value=0.6, p25=0.5, p50=0.65, p75=0.8,
        genre="progressive_trance",
    )
    check("within_range produces no suggestion", sugg is None)


def test_signature_overrides_position_template():
    print("\ntest_signature_overrides_position_template")
    msg = insight_for(
        "harmonic_stagnation", "Harmonic Stagnation",
        position=POSITION_ABOVE,
        user_value=0.7, p25=0.5, p50=0.6, p75=0.65,
        genre="progressive_trance",
        is_signature=True,
        signature_description="High stagnation is the trance signature.",
    )
    check("signature description is used", msg == "High stagnation is the trance signature.")


def test_signature_produces_no_suggestion():
    print("\ntest_signature_produces_no_suggestion")
    sugg = suggestion_for(
        "harmonic_stagnation", "Harmonic Stagnation",
        position=POSITION_ABOVE,
        user_value=0.7, p25=0.5, p50=0.6, p75=0.65,
        genre="progressive_trance",
        is_signature=True,
    )
    check("signature hit produces no suggestion", sugg is None)


def test_extreme_position_routes_correctly():
    print("\ntest_extreme_position_routes_correctly")
    for position in (POSITION_X_LOW, POSITION_X_HIGH):
        msg = insight_for(
            "kick_density", "Kick Density",
            position=position,
            user_value=20, p25=0.5, p50=1.0, p75=1.5,
            genre="ambient",
        )
        check(f"{position} produces insight",
              isinstance(msg, str) and len(msg) > 20)


def test_generic_fallback_when_dimension_unknown():
    print("\ntest_generic_fallback_when_dimension_unknown")
    msg = insight_for(
        "some_unknown_dimension", "Some Unknown Dimension",
        position=POSITION_BELOW,
        user_value=5, p25=10, p50=20, p75=30,
        genre="ambient",
    )
    check("generic insight produced",
          "Some Unknown Dimension" in msg or "some unknown dimension" in msg)
    check("generic insight mentions p25-p75",
          "10" in msg and "30" in msg)


def test_genre_human_formatting():
    print("\ntest_genre_human_formatting")
    msg = insight_for(
        "section_count", "Section Count",
        position=POSITION_WITHIN,
        user_value=9, p25=5, p50=9, p75=13,
        genre="progressive_trance",
    )
    check("genre rendered with spaces (not underscore)",
          "progressive trance" in msg)


def main():
    test_insight_within_range()
    test_insight_below_range_suggests_action()
    test_insight_within_range_has_no_suggestion()
    test_signature_overrides_position_template()
    test_signature_produces_no_suggestion()
    test_extreme_position_routes_correctly()
    test_generic_fallback_when_dimension_unknown()
    test_genre_human_formatting()
    report_and_exit()


if __name__ == "__main__":
    main()
