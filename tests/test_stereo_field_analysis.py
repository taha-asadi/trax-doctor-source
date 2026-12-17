"""Stereo field analysis (per-band width) — Phase 2B tests."""

from __future__ import annotations

import numpy as np

from tests._common         import check, report_and_exit
from tests._audio_fixtures import make_test_track, write_temp_wav

from audio_analysis.audio_loader   import AudioLoader
from audio_analysis.stereo_analysis import analyze_stereo
from mixing.stereo_field_analysis  import analyze_stereo_field


def test_stereo_widths_in_range():
    print("test_stereo_widths_in_range")
    samples = make_test_track(stereo=True, duration=10.0)
    with write_temp_wav(samples, 44100) as path:
        audio = AudioLoader().load_audio(path)
        stereo_dict = analyze_stereo(audio).to_dict()
        s = analyze_stereo_field(audio, stereo_dict, "progressive_trance")
    for attr in ("width_at_low", "width_at_mid", "width_at_high"):
        v = getattr(s, attr)
        check(f"{attr} in [0, 1]", 0.0 <= v <= 1.0,
              detail=f"got {v}")


def test_mono_source_returns_zero_widths():
    print("\ntest_mono_source_returns_zero_widths")
    samples = make_test_track(stereo=False, duration=5.0)
    with write_temp_wav(samples, 44100) as path:
        audio = AudioLoader().load_audio(path)
        s = analyze_stereo_field(audio, None, "progressive_trance")
    check("widths all 0 for mono source",
          s.width_at_low == 0.0 and s.width_at_mid == 0.0 and s.width_at_high == 0.0)
    check("mono insight present",
          any("mono" in i.lower() for i in s.insights))


def test_decorrelated_stereo_increases_width():
    """A track with significant L/R decorrelation should produce non-zero
    side energy. The synthetic make_test_track does a 5-sample delay on
    the right channel, which decorrelates highs more than lows."""
    print("\ntest_decorrelated_stereo_increases_width")
    samples = make_test_track(stereo=True, duration=8.0)
    with write_temp_wav(samples, 44100) as path:
        audio = AudioLoader().load_audio(path)
        stereo_dict = analyze_stereo(audio).to_dict()
        s = analyze_stereo_field(audio, stereo_dict, "progressive_trance")
    # Highs should have at least some width; lows should be near-mono
    check("high width > low width on decorrelated stereo",
          s.width_at_high > s.width_at_low,
          detail=f"low={s.width_at_low}, high={s.width_at_high}")


def test_bass_too_wide_flag():
    print("\ntest_bass_too_wide_flag")
    sr = 44100
    t = np.linspace(0, 5.0, int(sr * 5.0), endpoint=False)
    # Build heavily decorrelated bass (anti-phase L/R at 80 Hz)
    bass_l = 0.5 * np.sin(2 * np.pi * 80 * t)
    bass_r = -bass_l   # full anti-phase = max side energy
    stereo = np.stack([bass_l, bass_r], axis=1).astype(np.float32)
    with write_temp_wav(stereo, sr) as path:
        audio = AudioLoader().load_audio(path)
        stereo_dict = analyze_stereo(audio).to_dict()
        s = analyze_stereo_field(audio, stereo_dict, "progressive_trance")
    check("is_bass_too_wide = True for anti-phase bass",
          s.is_bass_too_wide,
          detail=f"width_at_low={s.width_at_low}")


def test_to_dict():
    print("\ntest_to_dict")
    samples = make_test_track(stereo=True, duration=5.0)
    with write_temp_wav(samples, 44100) as path:
        audio = AudioLoader().load_audio(path)
        s = analyze_stereo_field(audio, None, "progressive_trance")
    for k in ("width_at_low", "width_at_mid", "width_at_high",
              "is_bass_too_wide", "is_high_too_narrow",
              "mono_compatibility", "side_to_mid_ratio",
              "phase_correlation", "insights", "suggestions"):
        check(f"to_dict has {k}", k in s.to_dict())


def main():
    test_stereo_widths_in_range()
    test_mono_source_returns_zero_widths()
    test_decorrelated_stereo_increases_width()
    test_bass_too_wide_flag()
    test_to_dict()
    report_and_exit()


if __name__ == "__main__":
    main()
