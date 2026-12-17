"""End-to-end smoke for ReferenceComparison — Phase 2A.2.

Does NOT call the live Claude API. Instead:
  1. Builds a synthetic user_patterns dict that approximates the
     "Lange remix"-style progressive trance fixture.
  2. Runs the engine end-to-end.
  3. Verifies the response shape that /api/analyze would attach.
  4. Verifies frontend markup contains the new comparison panel.
"""

from __future__ import annotations

from pathlib import Path

from tests._common import check, report_and_exit

from analysis.reference_comparison import ReferenceComparison


def _lange_style_user_patterns():
    """Synthetic patterns approximating a typical Lange-style progressive
    trance remix — A minor, 130 bpm, drop-heavy, signature stagnation."""
    return {
        "harmonic":      {"unique_chords": 3, "harmonic_stagnation": 0.68},
        "rhythmic":      {"bass_syncopation": 0.42, "bass_notes_per_bar": 8.0,
                          "kick_notes_per_bar": 1.0, "bpm": 130},
        "structural":    {"section_count": 9, "total_bars": 192},
        "voice_leading": {"common_tone_pct": 0.68},
        "production":    {"track_count": 50, "eq_coverage": 38,
                          "compression_coverage": 12},
    }


def test_lange_fixture_comparison():
    print("test_lange_fixture_comparison")
    engine = ReferenceComparison()
    result = engine.compare(_lange_style_user_patterns(), "progressive_trance")

    check("comparison produced ≥ 6 dimensions",
          len(result.dimensions) >= 6, detail=f"got {len(result.dimensions)}")
    check("at least 1 style signature identified",
          len(result.style_signatures) >= 1,
          detail=f"signatures={len(result.style_signatures)}")
    check("overall_genre_fit in (0.5, 1.0]",
          0.5 < result.overall_genre_fit <= 1.0,
          detail=f"got {result.overall_genre_fit}")

    sig_keys = {d.dimension_key for d in result.dimensions if d.is_style_signature}
    check("harmonic_stagnation flagged as prog-trance signature",
          "harmonic_stagnation" in sig_keys)


def test_response_payload_shape():
    print("\ntest_response_payload_shape")
    engine = ReferenceComparison()
    payload = engine.compare(_lange_style_user_patterns(),
                               "progressive_trance").to_dict()

    for k in ("overall_genre_fit", "detected_genre", "dimensions",
               "standout_strengths", "growth_opportunities",
               "style_signatures", "kb_low_sample", "skipped_dimensions"):
        check(f"comparison.{k} present", k in payload)

    d0 = payload["dimensions"][0]
    for k in ("dimension_key", "dimension_name", "icon", "user_value",
               "genre_norm_p25", "genre_norm_p50", "genre_norm_p75",
               "user_percentile", "position", "insight",
               "actionable_suggestion", "is_style_signature",
               "pattern_family"):
        check(f"dimension carries {k}", k in d0)


def test_frontend_markup_contains_comparison_section():
    print("\ntest_frontend_markup_contains_comparison_section")
    html = Path("static/index.html").read_text()
    for marker in (
        "comparison-panel",
        "How Your Track Compares",
        "renderComparison",
        "setComparisonFilter",
        "cmp-filter-btn",
        "cmp-pos-pill",
        "cmp-sig-pill",
        "cmp-fit-circle",
    ):
        check(f"frontend has marker {marker!r}", marker in html)


def test_system_prompt_mentions_comparison():
    print("\ntest_system_prompt_mentions_comparison")
    py = Path("analyzer.py").read_text()
    for marker in (
        "REFERENCE COMPARISON DATA",
        "Style signatures",
        "growth opportunit",
        "_comparison_summary",
    ):
        check(f"analyzer.py has marker {marker!r}", marker in py)


def main():
    test_lange_fixture_comparison()
    test_response_payload_shape()
    test_frontend_markup_contains_comparison_section()
    test_system_prompt_mentions_comparison()
    report_and_exit()


if __name__ == "__main__":
    main()
