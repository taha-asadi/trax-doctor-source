"""Dynamic analysis — Phase 2B tests."""

from __future__ import annotations

import numpy as np

from tests._common         import check, report_and_exit
from tests._audio_fixtures import (
    make_test_track, write_temp_wav, synth_minor_triad,
)

from audio_analysis.audio_loader     import AudioLoader
from mixing.dynamic_analysis         import analyze_dynamics


def _analyze(samples: np.ndarray, sr: int = 44100, *, lr: float = 6.0,
              over: bool = False, under: bool = False, genre: str = "progressive_trance"):
    with write_temp_wav(samples, sr) as path:
        audio = AudioLoader().load_audio(path)
        loudness = {
            "loudness_range_lu": lr,
            "is_over_compressed":  over,
            "is_under_compressed": under,
        }
        return analyze_dynamics(audio, loudness, genre)


def test_crest_factor_finite():
    print("test_crest_factor_finite")
    samples = make_test_track(stereo=False, duration=10.0)
    d = _analyze(samples)
    check("crest_factor finite and > 0",
          np.isfinite(d.crest_factor) and d.crest_factor > 0,
          detail=f"got {d.crest_factor}")


def test_drum_punch_score_in_range():
    print("\ntest_drum_punch_score_in_range")
    samples = make_test_track(stereo=False, duration=10.0)
    d = _analyze(samples)
    check("drum_punch_score in [0, 1]",
          0.0 <= d.drum_punch_score <= 1.0,
          detail=f"got {d.drum_punch_score}")


def test_over_compression_insight():
    print("\ntest_over_compression_insight")
    samples = make_test_track(stereo=False, duration=10.0)
    d = _analyze(samples, lr=3.0, over=True)
    check("over_compressed flag propagated", d.is_over_compressed)
    check("over_compression insight present",
          any("compress" in i.lower() for i in d.insights))
    check("suggestion present", len(d.suggestions) >= 1)


def test_under_compression_insight():
    print("\ntest_under_compression_insight")
    samples = make_test_track(stereo=False, duration=10.0)
    d = _analyze(samples, lr=18.0, under=True)
    check("under_compressed flag propagated", d.is_under_compressed)
    check("under_compression suggestion mentions compression",
          any("compress" in s.lower() or "limiter" in s.lower() for s in d.suggestions))


def test_sustained_vs_transient_ratio():
    print("\ntest_sustained_vs_transient_ratio")
    samples = make_test_track(stereo=False, duration=10.0)
    d = _analyze(samples)
    check("sustained_vs_transient_ratio is positive",
          d.sustained_vs_transient_ratio > 0)


def test_to_dict():
    print("\ntest_to_dict")
    samples = make_test_track(stereo=False, duration=10.0)
    d = _analyze(samples)
    for k in ("crest_factor", "loudness_range_lu", "is_over_compressed",
              "is_under_compressed", "drum_punch_score",
              "sustained_vs_transient_ratio", "insights", "suggestions"):
        check(f"to_dict has {k}", k in d.to_dict())


def main():
    test_crest_factor_finite()
    test_drum_punch_score_in_range()
    test_over_compression_insight()
    test_under_compression_insight()
    test_sustained_vs_transient_ratio()
    test_to_dict()
    report_and_exit()


if __name__ == "__main__":
    main()
