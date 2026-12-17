"""MixAnalysis orchestrator + E2E — Phase 2B tests."""

from __future__ import annotations

from tests._common         import build_client, check, report_and_exit
from tests._audio_fixtures import make_test_track, write_temp_wav

from audio_analysis.audio_analyzer import AudioAnalyzer
from audio_analysis.audio_loader   import AudioLoader
from mixing.mix_analysis           import MixAnalysis, MixReport


def _run_pipeline():
    samples = make_test_track(stereo=True, duration=12.0)
    with write_temp_wav(samples, 44100) as path:
        aa = AudioAnalyzer()
        result = aa.analyze(path)
        return result


def test_mix_report_schema():
    print("test_mix_report_schema")
    result = _run_pipeline()
    mix = MixAnalysis()
    report = mix.analyze(
        audio_specific=result.audio_specific,
        user_patterns=result.user_patterns,
        genre="progressive_trance",
        audio=result.audio,
    )
    check("MixReport returned", isinstance(report, MixReport))
    d = report.to_dict()
    for k in ("overall_mix_quality", "genre", "frequency_balance",
              "dynamic_range", "stereo_field", "headroom",
              "masking_issues", "actionable_items", "genre_match_score",
              "has_audio_samples"):
        check(f"to_dict has {k}", k in d)


def test_overall_mix_quality_in_range():
    print("\ntest_overall_mix_quality_in_range")
    result = _run_pipeline()
    report = MixAnalysis().analyze(
        audio_specific=result.audio_specific,
        user_patterns=result.user_patterns,
        genre="progressive_trance",
        audio=result.audio,
    )
    check("overall_mix_quality in [0, 1]",
          0.0 <= report.overall_mix_quality <= 1.0,
          detail=f"got {report.overall_mix_quality}")
    check("genre_match_score in [0, 1]",
          0.0 <= report.genre_match_score <= 1.0,
          detail=f"got {report.genre_match_score}")


def test_actionable_items_sorted_by_severity():
    print("\ntest_actionable_items_sorted_by_severity")
    result = _run_pipeline()
    report = MixAnalysis().analyze(
        audio_specific=result.audio_specific,
        user_patterns=result.user_patterns,
        genre="progressive_trance",
        audio=result.audio,
    )
    if not report.actionable_items:
        check("no items to sort (skipping)", True)
        return
    severities = {"critical": 0, "moderate": 1, "minor": 2}
    positions = [severities[i.severity] for i in report.actionable_items]
    check("items sorted by severity (critical first)",
          positions == sorted(positions),
          detail=f"got {[i.severity for i in report.actionable_items]}")


def test_no_audio_degrades_gracefully():
    print("\ntest_no_audio_degrades_gracefully")
    result = _run_pipeline()
    # Drop the AudioFile — simulate .als path with no attached audio
    report = MixAnalysis().analyze(
        audio_specific=result.audio_specific,
        user_patterns=result.user_patterns,
        genre="progressive_trance",
        audio=None,
    )
    check("has_audio_samples = False",
          report.has_audio_samples is False)
    check("structurally valid report still returned",
          report.overall_mix_quality >= 0.0)
    check("masking_issues empty when no audio",
          report.masking_issues == [])


def test_actionable_items_have_required_fields():
    print("\ntest_actionable_items_have_required_fields")
    result = _run_pipeline()
    report = MixAnalysis().analyze(
        audio_specific=result.audio_specific,
        user_patterns=result.user_patterns,
        genre="progressive_trance",
        audio=result.audio,
    )
    for a in report.actionable_items:
        check(f"{a.category} item has issue",
              isinstance(a.issue, str) and len(a.issue) > 10)
        check(f"{a.category} item has suggestion",
              isinstance(a.suggestion, str) and len(a.suggestion) > 10)
        check(f"{a.category} item has valid severity",
              a.severity in ("minor", "moderate", "critical"))


def test_api_response_includes_mix_report():
    print("\ntest_api_response_includes_mix_report")
    client = build_client()
    samples = make_test_track(stereo=True, duration=10.0)
    with write_temp_wav(samples, 44100) as path:
        r = client.post(
            "/analyze",
            data={"mode": "auto"},
            files={"file": (path.name, path.open("rb"), "audio/wav")},
        )
    check("audio /analyze returns 200",
          r.status_code == 200, detail=f"got {r.status_code}")
    body = r.json()
    check("response.mix_report present on audio path",
          isinstance(body.get("mix_report"), dict))
    mr = body["mix_report"]
    check("mix_report has overall_mix_quality",
          "overall_mix_quality" in mr)
    check("mix_report has actionable_items",
          isinstance(mr.get("actionable_items"), list))


def main():
    test_mix_report_schema()
    test_overall_mix_quality_in_range()
    test_actionable_items_sorted_by_severity()
    test_no_audio_degrades_gracefully()
    test_actionable_items_have_required_fields()
    test_api_response_includes_mix_report()
    report_and_exit()


if __name__ == "__main__":
    main()
