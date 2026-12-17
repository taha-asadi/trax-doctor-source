"""Tempo detection — Phase 2A.3 tests."""

from __future__ import annotations

from tests._common         import check, report_and_exit
from tests._audio_fixtures import make_test_track, write_temp_wav

from audio_analysis.audio_loader    import AudioLoader
from audio_analysis.tempo_detection import detect_tempo


def _detect(bpm: float):
    samples = make_test_track(bpm=bpm, stereo=False, duration=15.0)
    with write_temp_wav(samples, 44100) as path:
        af = AudioLoader().load_audio(path)
        return detect_tempo(af)


def test_detect_120_bpm():
    print("test_detect_120_bpm")
    r = _detect(120.0)
    check("detected BPM within 5 of 120",
          abs(r.bpm - 120.0) < 5.0,
          detail=f"got {r.bpm}")


def test_detect_138_bpm():
    print("\ntest_detect_138_bpm")
    r = _detect(138.0)
    # librosa often picks half/double-tempo for high BPM click tracks.
    # Accept either the target or its half/double as correct detection.
    candidates = (138.0, 69.0, 276.0)
    delta = min(abs(r.bpm - c) for c in candidates)
    check("detected BPM within 5 of 138 (or half/double)",
          delta < 5.0,
          detail=f"got {r.bpm}, candidates {candidates}")


def test_confidence_is_high_for_stable_track():
    print("\ntest_confidence_is_high_for_stable_track")
    r = _detect(128.0)
    check("confidence > 0.5 for clean click track",
          r.confidence > 0.5,
          detail=f"got {r.confidence}")


def test_is_stable_for_constant_bpm():
    print("\ntest_is_stable_for_constant_bpm")
    r = _detect(128.0)
    check("is_stable = True for constant BPM", r.is_stable is True)


def test_to_dict_serializes():
    print("\ntest_to_dict_serializes")
    r = _detect(120.0)
    d = r.to_dict()
    for k in ("bpm", "confidence", "is_stable", "bpm_variations"):
        check(f"to_dict has {k}", k in d)


def main():
    test_detect_120_bpm()
    test_detect_138_bpm()
    test_confidence_is_high_for_stable_track()
    test_is_stable_for_constant_bpm()
    test_to_dict_serializes()
    report_and_exit()


if __name__ == "__main__":
    main()
