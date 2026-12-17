"""Key detection — Phase 2A.3 tests."""

from __future__ import annotations

from tests._common         import check, report_and_exit
from tests._audio_fixtures import (
    make_test_track, write_temp_wav, synth_minor_triad,
)

from audio_analysis.audio_loader import AudioLoader
from audio_analysis.key_detection import detect_key


def _detect_for_root(root_hz: float, duration: float = 6.0):
    samples = synth_minor_triad(root_hz, 44100, duration)
    with write_temp_wav(samples, 44100) as path:
        af = AudioLoader().load_audio(path)
        return detect_key(af)


def test_detect_a_minor():
    print("test_detect_a_minor")
    # A4 = 440 Hz → A minor triad (440, 528, 660)
    r = _detect_for_root(440.0)
    check("key = A", r.key == "A", detail=f"got {r.key}")
    check("mode = minor", r.mode == "minor", detail=f"got {r.mode}")
    check("confidence > 0.5",
          r.confidence > 0.5, detail=f"got {r.confidence}")


def test_detect_d_minor():
    print("\ntest_detect_d_minor")
    # D4 ≈ 293.66 Hz → D minor triad
    r = _detect_for_root(293.66)
    check("key = D", r.key == "D", detail=f"got {r.key}")
    check("mode = minor", r.mode == "minor", detail=f"got {r.mode}")


def test_chroma_distribution_shape():
    print("\ntest_chroma_distribution_shape")
    r = _detect_for_root(440.0)
    check("chroma_distribution has 12 bins",
          len(r.chroma_distribution) == 12)
    check("chroma sums to ~1.0",
          abs(sum(r.chroma_distribution) - 1.0) < 0.01)


def test_second_best_returned():
    print("\ntest_second_best_returned")
    r = _detect_for_root(440.0)
    check("second_best has key",       "key" in r.second_best)
    check("second_best has mode",      "mode" in r.second_best)
    check("second_best != detected",
          (r.second_best["key"], r.second_best["mode"]) != (r.key, r.mode))


def test_to_dict():
    print("\ntest_to_dict")
    r = _detect_for_root(440.0)
    d = r.to_dict()
    for k in ("key", "mode", "confidence", "chroma_distribution", "second_best"):
        check(f"to_dict has {k}", k in d)


def main():
    test_detect_a_minor()
    test_detect_d_minor()
    test_chroma_distribution_shape()
    test_second_best_returned()
    test_to_dict()
    report_and_exit()


if __name__ == "__main__":
    main()
