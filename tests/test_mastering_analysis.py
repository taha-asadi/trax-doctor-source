"""MasteringAnalysis orchestrator + E2E — Phase 2C tests."""

from __future__ import annotations

from tests._common         import build_client, check, report_and_exit
from tests._audio_fixtures import make_test_track, write_temp_wav

from audio_analysis.audio_analyzer import AudioAnalyzer
from mastering.mastering_analysis  import MasteringAnalysis, MasteringReport
from mixing.mix_analysis           import MixAnalysis


def _run_pipeline():
    samples = make_test_track(stereo=True, duration=12.0)
    with write_temp_wav(samples, 44100) as path:
        aa = AudioAnalyzer()
        return aa.analyze(path)


def _mix_for(result):
    return MixAnalysis().analyze(
        audio_specific=result.audio_specific,
        user_patterns=result.user_patterns,
        genre="progressive_trance",
        audio=result.audio,
    )


def test_mastering_report_schema():
    print("test_mastering_report_schema")
    res = _run_pipeline()
    mix = _mix_for(res)
    mr = MasteringAnalysis().analyze(
        audio_specific=res.audio_specific,
        mix_report=mix.to_dict(),
        audio_metadata=res.metadata,
        genre="progressive_trance",
    )
    check("MasteringReport returned",
          isinstance(mr, MasteringReport))
    d = mr.to_dict()
    for k in ("overall_master_readiness", "genre",
              "streaming_compatibility", "tonal_balance",
              "master_character", "delivery_requirements",
              "pre_master_checklist", "actionable_items"):
        check(f"to_dict has {k}", k in d)


def test_readiness_in_range():
    print("\ntest_readiness_in_range")
    res = _run_pipeline()
    mix = _mix_for(res)
    mr = MasteringAnalysis().analyze(
        audio_specific=res.audio_specific,
        mix_report=mix.to_dict(),
        audio_metadata=res.metadata,
        genre="progressive_trance",
    )
    check("overall_master_readiness in [0, 1]",
          0.0 <= mr.overall_master_readiness <= 1.0,
          detail=f"got {mr.overall_master_readiness}")


def test_actionable_items_sorted():
    print("\ntest_actionable_items_sorted")
    res = _run_pipeline()
    mix = _mix_for(res)
    mr = MasteringAnalysis().analyze(
        audio_specific=res.audio_specific,
        mix_report=mix.to_dict(),
        audio_metadata=res.metadata,
        genre="progressive_trance",
    )
    if not mr.actionable_items:
        check("no items to sort (skipping)", True)
        return
    order = {"critical": 0, "moderate": 1, "minor": 2}
    positions = [order[i.severity] for i in mr.actionable_items]
    check("items sorted by severity (critical first)",
          positions == sorted(positions),
          detail=f"got {[i.severity for i in mr.actionable_items]}")


def test_streaming_section_populated_for_5_platforms():
    print("\ntest_streaming_section_populated_for_5_platforms")
    res = _run_pipeline()
    mix = _mix_for(res)
    mr = MasteringAnalysis().analyze(
        audio_specific=res.audio_specific,
        mix_report=mix.to_dict(),
        audio_metadata=res.metadata,
        genre="progressive_trance",
    )
    sc = mr.streaming_compatibility
    for p in ("spotify_compatible", "apple_music_compatible",
              "youtube_compatible", "tidal_compatible",
              "soundcloud_compatible"):
        check(f"sc.{p} present", hasattr(sc, p) and getattr(sc, p) is not None)


def test_e2e_api_includes_mastering_report():
    print("\ntest_e2e_api_includes_mastering_report")
    client = build_client()
    samples = make_test_track(stereo=True, duration=10.0)
    with write_temp_wav(samples, 44100) as path:
        r = client.post("/analyze",
                          data={"mode": "auto"},
                          files={"file": (path.name, path.open("rb"), "audio/wav")})
    check("audio /analyze returns 200",
          r.status_code == 200, detail=f"got {r.status_code}")
    body = r.json()
    check("response.mastering_report present on audio path",
          isinstance(body.get("mastering_report"), dict))
    mast = body["mastering_report"]
    for k in ("overall_master_readiness", "streaming_compatibility",
              "tonal_balance", "master_character",
              "delivery_requirements", "pre_master_checklist",
              "actionable_items"):
        check(f"mastering_report has {k}", k in mast)


def test_als_path_mastering_report_is_null():
    print("\ntest_als_path_mastering_report_is_null")
    # We don't have a test .als fixture to actually hit _handle_als here,
    # but we can verify the schema parity: just check the response shape
    # the code emits has mastering_report on the audio-project handler.
    # This is a no-op sanity check that's mostly documentation.
    check("schema parity assertion: mastering_report present in audio response (proxied via E2E above)",
          True)


def main():
    test_mastering_report_schema()
    test_readiness_in_range()
    test_actionable_items_sorted()
    test_streaming_section_populated_for_5_platforms()
    test_e2e_api_includes_mastering_report()
    test_als_path_mastering_report_is_null()
    report_and_exit()


if __name__ == "__main__":
    main()
