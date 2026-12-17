"""audio→user_patterns bridge — Phase 2A.3 tests.

Verifies the audio-derived user_patterns dict has the schema the
ReferenceComparison engine consumes (same shape as .als-derived).
"""

from __future__ import annotations

from tests._common         import check, report_and_exit
from tests._audio_fixtures import make_test_track, write_temp_wav

from analysis.reference_comparison import ReferenceComparison
from audio_analysis.audio_analyzer import AudioAnalyzer


def _run_pipeline():
    samples = make_test_track(stereo=True)
    with write_temp_wav(samples, 44100) as path:
        return AudioAnalyzer().analyze(path)


def test_user_patterns_schema():
    print("test_user_patterns_schema")
    res = _run_pipeline()
    up = res.user_patterns
    for k in ("harmonic", "rhythmic", "structural", "voice_leading", "production"):
        check(f"user_patterns.{k} present",
              k in up and isinstance(up[k], dict),
              detail=f"got {type(up.get(k)).__name__}")
    check("user_patterns.analysis_source = 'audio'",
          up.get("analysis_source") == "audio")


def test_rhythmic_has_bpm():
    print("\ntest_rhythmic_has_bpm")
    res = _run_pipeline()
    bpm = res.user_patterns["rhythmic"].get("bpm")
    check("bpm present and reasonable",
          bpm is not None and 60 < bpm < 200,
          detail=f"got {bpm}")


def test_structural_has_section_count_and_bars():
    print("\ntest_structural_has_section_count_and_bars")
    res = _run_pipeline()
    sc = res.user_patterns["structural"].get("section_count")
    tb = res.user_patterns["structural"].get("total_bars")
    check("section_count present", sc is not None and sc >= 1)
    check("total_bars present", tb is not None and tb >= 1)


def test_audio_user_patterns_compatible_with_comparison_engine():
    print("\ntest_audio_user_patterns_compatible_with_comparison_engine")
    res = _run_pipeline()
    # Run the comparison engine against the audio-derived patterns and a
    # known genre. We expect SOMETHING (non-empty result) to come back.
    engine = ReferenceComparison()
    result = engine.compare(res.user_patterns, "progressive_trance")
    check("comparison returns ComparisonResult", result is not None)
    check("≥1 dimension emitted from audio patterns",
          len(result.dimensions) >= 1,
          detail=f"got {len(result.dimensions)} dims, skipped={result.skipped_dimensions}")


def test_voice_leading_and_production_empty_for_audio():
    print("\ntest_voice_leading_and_production_empty_for_audio")
    res = _run_pipeline()
    check("voice_leading empty (audio can't infer)",
          res.user_patterns["voice_leading"] == {})
    check("production empty (audio can't infer track count etc)",
          res.user_patterns["production"] == {})


def main():
    test_user_patterns_schema()
    test_rhythmic_has_bpm()
    test_structural_has_section_count_and_bars()
    test_audio_user_patterns_compatible_with_comparison_engine()
    test_voice_leading_and_production_empty_for_audio()
    report_and_exit()


if __name__ == "__main__":
    main()
