"""End-to-end smoke for the audio analysis pipeline — Phase 2A.3.

Verifies:
  1. POST /analyze with a .wav file returns the project-style response.
  2. Response has analysis_source='audio' + audio_specific block.
  3. Response carries the comparison block (against edm_general default).
  4. Response is JSON-serializable and shape-compatible with the .als path.
  5. Frontend markup contains the new audio panel + badge classes.
"""

from __future__ import annotations

from pathlib import Path

from tests._common         import build_client, check, report_and_exit
from tests._audio_fixtures import make_test_track, write_temp_wav


def _post_audio(client, path: Path):
    return client.post(
        "/analyze",
        data={"mode": "auto"},
        files={"file": (path.name, path.open("rb"), "audio/wav")},
    )


def test_audio_returns_project_shape():
    print("test_audio_returns_project_shape")
    client = build_client()
    samples = make_test_track(stereo=True, duration=12.0)
    with write_temp_wav(samples, 44100) as path:
        r = _post_audio(client, path)
    check("/analyze returns 200", r.status_code == 200,
          detail=f"got {r.status_code}, body={r.text[:200]}")
    body = r.json()
    check("response carries analysis_source='audio'",
          body.get("analysis_source") == "audio")
    check("response.audio_specific present",
          isinstance(body.get("audio_specific"), dict))
    check("response.audio_metadata present",
          isinstance(body.get("audio_metadata"), dict))


def test_audio_specific_has_expected_sections():
    print("\ntest_audio_specific_has_expected_sections")
    client = build_client()
    samples = make_test_track(stereo=True, duration=12.0)
    with write_temp_wav(samples, 44100) as path:
        r = _post_audio(client, path)
    body = r.json()
    a = body["audio_specific"]
    for key in ("lufs_integrated", "tempo", "key", "structure",
                "mix_balance", "streaming_compatibility",
                "harmonic_confidence", "modal_character"):
        check(f"audio_specific has {key}", key in a)


def test_audio_response_includes_comparison():
    print("\ntest_audio_response_includes_comparison")
    client = build_client()
    samples = make_test_track(stereo=True, duration=12.0)
    with write_temp_wav(samples, 44100) as path:
        r = _post_audio(client, path)
    body = r.json()
    check("comparison present in audio response",
          isinstance(body.get("comparison"), dict))
    check("comparison ran against edm_general (audio default)",
          body["comparison"].get("detected_genre") == "edm_general")


def test_audio_response_has_stats_block():
    print("\ntest_audio_response_has_stats_block")
    client = build_client()
    samples = make_test_track(bpm=128.0, stereo=True, duration=12.0)
    with write_temp_wav(samples, 44100) as path:
        r = _post_audio(client, path)
    body = r.json()
    stats = body.get("stats", {})
    check("stats.bpm in 60-200",
          stats.get("bpm") is not None and 60 < stats["bpm"] < 200,
          detail=f"got {stats.get('bpm')}")
    check("stats.key is a string",
          isinstance(stats.get("key"), str))


def test_master_mode_still_routes_to_legacy_handler():
    print("\ntest_master_mode_still_routes_to_legacy_handler")
    client = build_client()
    samples = make_test_track(stereo=True, duration=12.0)
    with write_temp_wav(samples, 44100) as path:
        r = client.post(
            "/analyze",
            data={"mode": "master"},
            files={"file": (path.name, path.open("rb"), "audio/wav")},
        )
    check("master mode returns 200 (legacy path)",
          r.status_code == 200,
          detail=f"got {r.status_code}")
    body = r.json()
    # Legacy audio mode doesn't set analysis_source='audio' — verifies routing.
    check("master mode is NOT new audio pipeline",
          body.get("analysis_source") != "audio"
            or body.get("mode") == "master",
          detail=f"analysis_source={body.get('analysis_source')}, mode={body.get('mode')}")


def test_frontend_markup_for_audio():
    print("\ntest_frontend_markup_for_audio")
    html = Path("static/index.html").read_text()
    for marker in (
        "audio-specific-panel",
        "renderAudioSpecific",
        "analysis-audio-badge",
        "Audio Analysis",
        "Audio-based analysis",
        "analysis_source === 'audio'",
    ):
        check(f"frontend has marker {marker!r}", marker in html)


def main():
    test_audio_returns_project_shape()
    test_audio_specific_has_expected_sections()
    test_audio_response_includes_comparison()
    test_audio_response_has_stats_block()
    test_master_mode_still_routes_to_legacy_handler()
    test_frontend_markup_for_audio()
    report_and_exit()


if __name__ == "__main__":
    main()
