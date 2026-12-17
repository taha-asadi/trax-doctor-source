"""Analyzer integration — Phase 2A.2 tests.

Verifies the comparison engine is wired into the analyzer flow:
  - `_build_user_message` produces a comparison block when given comparison data
  - `_comparison_summary` renders signatures, opportunities, strengths
  - SYSTEM_PROMPT mentions the comparison contract

We deliberately don't call the live Claude API in tests; we only verify
the request payload assembly.
"""

from __future__ import annotations

from tests._common import check, report_and_exit

from analyzer import _build_user_message, _comparison_summary, SYSTEM_PROMPT
from analysis.reference_comparison import ReferenceComparison


def _synthetic_prog_trance_patterns():
    return {
        "harmonic":      {"unique_chords": 3, "harmonic_stagnation": 0.68},
        "rhythmic":      {"bass_syncopation": 0.05, "bass_notes_per_bar": 8.0, "bpm": 130},
        "structural":    {"section_count": 9, "total_bars": 192},
        "voice_leading": {"common_tone_pct": 0.68},
        "production":    {"track_count": 50, "eq_coverage": 38, "compression_coverage": 12},
    }


def _make_mock_project_data():
    """Minimal stub satisfying _build_user_message attribute lookups."""
    class Stub: pass
    d = Stub()
    d.ableton_version = "12.0"
    d.bpm = 130
    d.time_signature_numerator = 4
    d.time_signature_denominator = 4
    d.estimated_key = "A"
    d.estimated_scale = "minor"
    d.arrangement_length_bars = 192
    d.total_clips = 50
    d.raw_note_pool = []
    d.tracks = []
    d.track_relationships = {}
    # Fields consumed by _musical_intelligence_summary
    d.harmonic_journey = {}
    d.hook_assessments = {}
    d.tension_map = {}
    d.emotional_arc = {}
    d.sections = []
    return d


def _make_mock_scores():
    class S: pass
    s = S()
    s.arrangement = 8
    s.harmony = 7
    s.groove = 8
    s.completion = 9
    s.complexity_state = "AT"
    s.complexity_numeric = 7
    s.mix = 7
    s.total = 7.7
    return s


def test_comparison_summary_renders_signatures_and_opportunities():
    print("test_comparison_summary_renders_signatures_and_opportunities")
    engine = ReferenceComparison()
    result = engine.compare(_synthetic_prog_trance_patterns(), "progressive_trance")
    summary = _comparison_summary(result)
    check("non-empty summary",
          isinstance(summary, str) and len(summary) > 100)
    check("mentions signatures section",
          "Style signatures" in summary or "signatures" in summary.lower())
    check("mentions growth opportunities",
          "Growth opportunities" in summary or "opportunities" in summary.lower())


def test_comparison_summary_handles_none():
    print("\ntest_comparison_summary_handles_none")
    check("None comparison returns 'Not available.'",
          _comparison_summary(None) == "  Not available.")


def test_build_user_message_includes_comparison_section():
    print("\ntest_build_user_message_includes_comparison_section")
    engine = ReferenceComparison()
    result = engine.compare(_synthetic_prog_trance_patterns(), "progressive_trance")
    msg = _build_user_message(
        _make_mock_project_data(), _make_mock_scores(),
        detected_genre="progressive_trance",
        comparison=result,
    )
    check("user message contains Reference Comparison section",
          "Reference Comparison" in msg)
    check("user message mentions progressive_trance",
          "progressive_trance" in msg or "progressive trance" in msg)


def test_build_user_message_without_comparison():
    print("\ntest_build_user_message_without_comparison")
    msg = _build_user_message(
        _make_mock_project_data(), _make_mock_scores(),
        detected_genre="progressive_trance",
        comparison=None,
    )
    check("user message still has Reference Comparison section header",
          "Reference Comparison" in msg)
    check("section says Not available when no data",
          "Not available" in msg)


def test_system_prompt_mentions_comparison_contract():
    print("\ntest_system_prompt_mentions_comparison_contract")
    for marker in (
        "REFERENCE COMPARISON DATA",
        "growth opportunit",
        "Style signatures",
        "comparison",
    ):
        check(f"SYSTEM_PROMPT mentions {marker!r}",
              marker in SYSTEM_PROMPT)


def main():
    test_comparison_summary_renders_signatures_and_opportunities()
    test_comparison_summary_handles_none()
    test_build_user_message_includes_comparison_section()
    test_build_user_message_without_comparison()
    test_system_prompt_mentions_comparison_contract()
    report_and_exit()


if __name__ == "__main__":
    main()
