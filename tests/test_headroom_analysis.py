"""Headroom analysis — Phase 2B tests."""

from __future__ import annotations

import numpy as np

from tests._common         import check, report_and_exit
from tests._audio_fixtures import make_test_track, write_temp_wav

from audio_analysis.audio_loader import AudioLoader
from mixing.headroom_analysis    import analyze_headroom


def test_peak_and_rms_finite():
    print("test_peak_and_rms_finite")
    samples = make_test_track(stereo=False, duration=8.0)
    with write_temp_wav(samples, 44100) as path:
        audio = AudioLoader().load_audio(path)
        h = analyze_headroom(audio)
    check("peak_db finite and < 0",
          np.isfinite(h.peak_db) and h.peak_db <= 0.0,
          detail=f"got {h.peak_db}")
    check("rms_db finite and < peak_db",
          np.isfinite(h.rms_db) and h.rms_db <= h.peak_db,
          detail=f"peak={h.peak_db}, rms={h.rms_db}")


def test_no_clipping_in_safe_track():
    print("\ntest_no_clipping_in_safe_track")
    samples = make_test_track(stereo=False, duration=8.0)
    with write_temp_wav(samples, 44100) as path:
        audio = AudioLoader().load_audio(path)
        h = analyze_headroom(audio)
    check("no clipping detected", not h.clipping_detected)


def test_clipping_detected_when_hot():
    print("\ntest_clipping_detected_when_hot")
    sr = 44100
    samples = np.ones(int(sr * 3.0), dtype=np.float32)    # constant +1.0
    with write_temp_wav(samples, sr) as path:
        audio = AudioLoader().load_audio(path)
        h = analyze_headroom(audio)
    check("clipping detected", h.clipping_detected)
    check("not ready for mastering", not h.is_ready_for_mastering)
    check("suggestion mentions reducing gain",
          any("reduce" in s.lower() or "drop" in s.lower() for s in h.suggestions))


def test_suggested_gain_pushes_to_target():
    print("\ntest_suggested_gain_pushes_to_target")
    sr = 44100
    # Quiet track — peak around -20 dBFS
    samples = (0.1 * np.sin(2 * np.pi * 440 * np.linspace(0, 5, int(sr * 5)))).astype(np.float32)
    with write_temp_wav(samples, sr) as path:
        audio = AudioLoader().load_audio(path)
        h = analyze_headroom(audio)
    # Target is -6 dBFS, peak around -20 → suggested_gain ≈ +14
    check("suggested_pre_master_gain > 0 for quiet track",
          h.suggested_pre_master_gain > 5.0,
          detail=f"got {h.suggested_pre_master_gain}")


def test_ready_for_mastering_when_clean():
    print("\ntest_ready_for_mastering_when_clean")
    sr = 44100
    # Peak around -6 dBFS, no clipping
    samples = (0.5 * np.sin(2 * np.pi * 440 * np.linspace(0, 5, int(sr * 5)))).astype(np.float32)
    with write_temp_wav(samples, sr) as path:
        audio = AudioLoader().load_audio(path)
        h = analyze_headroom(audio)
    check("ready_for_mastering True for clean -6 dBFS",
          h.is_ready_for_mastering,
          detail=f"peak={h.peak_db}")


def test_to_dict():
    print("\ntest_to_dict")
    samples = make_test_track(stereo=False, duration=5.0)
    with write_temp_wav(samples, 44100) as path:
        audio = AudioLoader().load_audio(path)
        h = analyze_headroom(audio)
    for k in ("peak_db", "rms_db", "headroom_db", "clipping_detected",
              "intersample_peaks_detected", "is_ready_for_mastering",
              "suggested_pre_master_gain", "insights", "suggestions"):
        check(f"to_dict has {k}", k in h.to_dict())


def main():
    test_peak_and_rms_finite()
    test_no_clipping_in_safe_track()
    test_clipping_detected_when_hot()
    test_suggested_gain_pushes_to_target()
    test_ready_for_mastering_when_clean()
    test_to_dict()
    report_and_exit()


if __name__ == "__main__":
    main()
