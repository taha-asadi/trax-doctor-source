"""ReferenceComparison engine — Phase 2A.2 tests."""

from __future__ import annotations

from tests._common import check, report_and_exit

from analysis.reference_comparison import (
    ReferenceComparison, ComparisonResult, DimensionComparison,
    POSITION_WITHIN, POSITION_BELOW, POSITION_ABOVE,
    POSITION_X_LOW, POSITION_X_HIGH,
    _classify_position, _percentile_within,
)


def test_classify_position():
    print("test_classify_position")
    # within: 5 is between p25=2 p50=4 p75=6
    check("5 in (2,4,6) → within",   _classify_position(5, 2, 4, 6) == POSITION_WITHIN)
    check("3 in (2,4,6) → within",   _classify_position(3, 2, 4, 6) == POSITION_WITHIN)
    # below: 1 < p25=2 but > fence (2 - 2*4 = -6)
    check("1 in (2,4,6) → below",    _classify_position(1, 2, 4, 6) == POSITION_BELOW)
    # above: 8 > p75=6 but < fence (6 + 2*4 = 14)
    check("8 in (2,4,6) → above",    _classify_position(8, 2, 4, 6) == POSITION_ABOVE)
    # extreme low: -20 < (2 - 2*4) = -6
    check("-20 in (2,4,6) → extreme_low",
          _classify_position(-20, 2, 4, 6) == POSITION_X_LOW)
    # extreme high: 100 > (6 + 2*4) = 14
    check("100 in (2,4,6) → extreme_high",
          _classify_position(100, 2, 4, 6) == POSITION_X_HIGH)


def test_percentile_within():
    print("\ntest_percentile_within")
    # p50 → 0.5
    check("p50 anchor returns ~0.5",
          abs(_percentile_within(4, 2, 4, 6) - 0.5) < 0.01,
          detail=f"got {_percentile_within(4, 2, 4, 6)}")
    check("p25 anchor returns ~0.25",
          abs(_percentile_within(2, 2, 4, 6) - 0.25) < 0.01)
    check("p75 anchor returns ~0.75",
          abs(_percentile_within(6, 2, 4, 6) - 0.75) < 0.01)
    check("very high returns 1.0",
          _percentile_within(100, 2, 4, 6) == 1.0)
    check("very low returns 0.0",
          _percentile_within(-100, 2, 4, 6) == 0.0)


def _synthetic_progressive_trance():
    """Realistic prog-trance user_patterns dict."""
    return {
        "harmonic": {
            "unique_chords":        3,
            "harmonic_stagnation":  0.68,
        },
        "rhythmic": {
            "bass_syncopation":     0.42,
            "bass_notes_per_bar":   8.0,
            "kick_notes_per_bar":   1.0,
            "bpm":                  130,
        },
        "structural": {
            "section_count":        9,
            "total_bars":           192,
        },
        "voice_leading": {
            "common_tone_pct":      0.68,
        },
        "production": {
            "track_count":          50,
            "eq_coverage":          38,
            "compression_coverage": 12,
        },
    }


def test_compare_returns_result():
    print("\ntest_compare_returns_result")
    engine = ReferenceComparison()
    result = engine.compare(_synthetic_progressive_trance(), "progressive_trance")
    check("returns ComparisonResult", isinstance(result, ComparisonResult))
    check("detected_genre echoed", result.detected_genre == "progressive_trance")
    check("at least 6 dimensions produced",
          len(result.dimensions) >= 6,
          detail=f"got {len(result.dimensions)}")
    check("overall_genre_fit in [0,1]",
          0.0 <= result.overall_genre_fit <= 1.0)


def test_signatures_emerge_for_prog_trance():
    print("\ntest_signatures_emerge_for_prog_trance")
    engine = ReferenceComparison()
    result = engine.compare(_synthetic_progressive_trance(), "progressive_trance")
    sig_keys = {d.dimension_key for d in result.dimensions if d.is_style_signature}
    check("harmonic_stagnation flagged as signature",
          "harmonic_stagnation" in sig_keys)
    check("unique_chord_count flagged as signature",
          "unique_chord_count" in sig_keys)


def test_growth_opportunities_identify_outliers():
    print("\ntest_growth_opportunities_identify_outliers")
    engine = ReferenceComparison()
    # Bass syncopation set far below the prog_trance norm
    user = _synthetic_progressive_trance()
    user["rhythmic"]["bass_syncopation"] = 0.05
    result = engine.compare(user, "progressive_trance")
    keys = {d.dimension_key: d for d in result.dimensions}
    bs = keys.get("bass_syncopation")
    check("bass_syncopation found", bs is not None)
    if bs:
        check("bass_syncopation flagged below or extreme_low",
              bs.position in (POSITION_BELOW, POSITION_X_LOW),
              detail=f"got {bs.position}")
        check("bass_syncopation has actionable suggestion",
              bs.actionable_suggestion is not None)


def test_missing_user_value_skips_dimension():
    print("\ntest_missing_user_value_skips_dimension")
    engine = ReferenceComparison()
    user = _synthetic_progressive_trance()
    del user["rhythmic"]["bass_syncopation"]
    result = engine.compare(user, "progressive_trance")
    keys = {d.dimension_key for d in result.dimensions}
    check("bass_syncopation skipped when missing",
          "bass_syncopation" not in keys)
    check("bass_syncopation in skipped_dimensions",
          "bass_syncopation" in result.skipped_dimensions)


def test_unknown_genre_returns_empty():
    print("\ntest_unknown_genre_returns_empty")
    engine = ReferenceComparison()
    result = engine.compare(_synthetic_progressive_trance(), "not_a_real_genre")
    check("no dimensions for unknown genre",
          len(result.dimensions) == 0)
    check("overall_genre_fit = 0",
          result.overall_genre_fit == 0.0)


def test_low_sample_genre_flagged():
    print("\ntest_low_sample_genre_flagged")
    engine = ReferenceComparison()
    # reggaeton is in low_sample_genres
    result = engine.compare(_synthetic_progressive_trance(), "reggaeton")
    check("kb_low_sample = True for reggaeton",
          result.kb_low_sample is True)


def test_to_dict_serialization():
    print("\ntest_to_dict_serialization")
    import json
    engine = ReferenceComparison()
    result = engine.compare(_synthetic_progressive_trance(), "progressive_trance")
    d = result.to_dict()
    # Round-trip through json
    s = json.dumps(d)
    check("to_dict json-serializable", isinstance(s, str) and len(s) > 100)
    parsed = json.loads(s)
    check("round-trip preserves overall_genre_fit",
          parsed["overall_genre_fit"] == result.overall_genre_fit)
    check("dimensions list preserved",
          len(parsed["dimensions"]) == len(result.dimensions))


def test_compare_family_methods():
    print("\ntest_compare_family_methods")
    engine = ReferenceComparison()
    user = _synthetic_progressive_trance()
    for method_name, family in [
        ("compare_harmonic_motion",      "harmonic"),
        ("compare_rhythmic_profile",     "rhythmic"),
        ("compare_structural_template",  "structural"),
        ("compare_voice_leading",        "voice_leading"),
        ("compare_production_pattern",   "production"),
    ]:
        method = getattr(engine, method_name)
        dims = method(user, "progressive_trance")
        check(f"{method_name} returns list", isinstance(dims, list))
        check(f"{method_name} only emits {family} family",
              all(d.pattern_family == family for d in dims))


def main():
    test_classify_position()
    test_percentile_within()
    test_compare_returns_result()
    test_signatures_emerge_for_prog_trance()
    test_growth_opportunities_identify_outliers()
    test_missing_user_value_skips_dimension()
    test_unknown_genre_returns_empty()
    test_low_sample_genre_flagged()
    test_to_dict_serialization()
    test_compare_family_methods()
    report_and_exit()


if __name__ == "__main__":
    main()
