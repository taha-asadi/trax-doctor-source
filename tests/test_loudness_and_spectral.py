"""Loudness + spectral + stereo analysis — Phase 2A.3 tests."""

from __future__ import annotations

import numpy as np

from tests._common         import check, report_and_exit
from tests._audio_fixtures import (
    make_test_track, synth_minor_triad, write_temp_wav,
)

from audio_analysis.audio_loader      import AudioLoader
from audio_analysis.loudness_analysis import analyze_loudness
from audio_analysis.spectral_analysis import analyze_spectral
from audio_analysis.stereo_analysis   import analyze_stereo


def _load_synth():
    samples = make_test_track(stereo=True)
    return write_temp_wav(samples, 44100)


def test_loudness_lufs_measured():
    print("test_loudness_lufs_measured")
    with _load_synth() as path:
        af = AudioLoader().load_audio(path)
        L = analyze_loudness(af)
    check("integrated_lufs finite",
          np.isfinite(L.integrated_lufs),
          detail=f"got {L.integrated_lufs}")
    check("loudness_range_lu >= 0",
          L.loudness_range_lu >= 0)
    check("true_peak_dbtp ≤ 0 (synthetic doesn't clip)",
          L.true_peak_dbtp <= 0,
          detail=f"got {L.true_peak_dbtp}")
    check("streaming_target_match has 6 platforms",
          len(L.streaming_target_match) == 6)


def test_spectral_bands_emit():
    print("\ntest_spectral_bands_emit")
    with _load_synth() as path:
        af = AudioLoader().load_audio(path)
        S = analyze_spectral(af)
    for field in ("bass_energy_db", "low_mid_energy_db", "mid_energy_db",
                  "high_mid_energy_db", "treble_energy_db"):
        v = getattr(S, field)
        check(f"{field} is float and ≤ 0",
              isinstance(v, float) and v <= 0.0,
              detail=f"{field}={v}")
    check("centroid_mean > 0", S.spectral_centroid_mean > 0)


def test_spectral_flags_present():
    print("\ntest_spectral_flags_present")
    with _load_synth() as path:
        af = AudioLoader().load_audio(path)
        S = analyze_spectral(af)
    for flag in ("is_muddy", "is_thin", "is_harsh"):
        v = getattr(S, flag)
        check(f"{flag} is bool", isinstance(v, bool))


def test_stereo_for_stereo_source():
    print("\ntest_stereo_for_stereo_source")
    with _load_synth() as path:
        af = AudioLoader().load_audio(path)
        ST = analyze_stereo(af)
    check("stereo result returned for stereo source", ST is not None)
    check("width in [0, 1]", 0.0 <= ST.width <= 1.0)
    check("phase_correlation in [-1, 1]",
          -1.0 <= ST.phase_correlation <= 1.0)


def test_stereo_none_for_mono_source():
    print("\ntest_stereo_none_for_mono_source")
    samples = synth_minor_triad(440.0, 44100, 3.0)
    with write_temp_wav(samples, 44100) as path:
        af = AudioLoader().load_audio(path)
        ST = analyze_stereo(af)
    check("stereo result is None for mono source", ST is None)


def main():
    test_loudness_lufs_measured()
    test_spectral_bands_emit()
    test_spectral_flags_present()
    test_stereo_for_stereo_source()
    test_stereo_none_for_mono_source()
    report_and_exit()


if __name__ == "__main__":
    main()
