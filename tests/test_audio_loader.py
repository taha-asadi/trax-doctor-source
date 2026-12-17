"""AudioLoader — Phase 2A.3 tests."""

from __future__ import annotations

import numpy as np

from tests._common         import check, expect_raises, report_and_exit
from tests._audio_fixtures import (
    make_test_track, write_temp_wav, synth_minor_triad,
)

from audio_analysis.audio_loader import AudioLoader, AudioLoadError


def test_load_wav_path():
    print("test_load_wav_path")
    samples = make_test_track(stereo=True)
    with write_temp_wav(samples, 44100) as path:
        af = AudioLoader().load_audio(path)
        check("returned AudioFile", af is not None)
        check("sample_rate = 44100", af.sample_rate == 44100)
        check("format = wav", af.original_format == "wav")
        check("is_stereo_source = True", af.is_stereo_source is True)
        check("duration ≈ 15s",
              abs(af.duration_seconds - 15.0) < 0.05)
        check("samples are mono buffer", af.samples.ndim == 1)
        check("stereo_samples shape (2, N)",
              af.stereo_samples is not None and af.stereo_samples.shape[0] == 2)


def test_load_wav_bytes():
    print("\ntest_load_wav_bytes")
    samples = make_test_track(stereo=False)
    with write_temp_wav(samples, 44100) as path:
        content = path.read_bytes()
    af = AudioLoader().load_audio(content, filename_hint="x.wav")
    check("bytes load returns AudioFile",
          af is not None and af.duration_seconds > 0)
    check("mono source has stereo_samples=None",
          af.stereo_samples is None and af.is_stereo_source is False)


def test_load_resamples_to_target_sr():
    print("\ntest_load_resamples_to_target_sr")
    # 22050 source → loader resamples to 44100
    samples = synth_minor_triad(440.0, 22050, 3.0)
    with write_temp_wav(samples, 22050) as path:
        af = AudioLoader(target_sample_rate=44100).load_audio(path)
        check("resample to 44100", af.sample_rate == 44100)
        check("duration preserved (3s)",
              abs(af.duration_seconds - 3.0) < 0.05)


def test_unsupported_format_raises():
    print("\ntest_unsupported_format_raises")
    expect_raises("unknown extension raises",
                  AudioLoadError,
                  AudioLoader().load_audio, "/tmp/nonexistent.xyz")


def test_missing_file_raises():
    print("\ntest_missing_file_raises")
    expect_raises("missing file raises",
                  AudioLoadError,
                  AudioLoader().load_audio, "/tmp/definitely_does_not_exist_12345.wav")


def test_very_short_audio_raises():
    print("\ntest_very_short_audio_raises")
    # 0.3 seconds is below the 1.0s minimum.
    samples = np.zeros(int(0.3 * 44100), dtype=np.float32)
    with write_temp_wav(samples, 44100) as path:
        expect_raises("audio <1s raises",
                      AudioLoadError,
                      AudioLoader().load_audio, path)


def test_nan_samples_clamped():
    print("\ntest_nan_samples_clamped")
    samples = synth_minor_triad(440.0, 44100, 3.0)
    samples[100] = np.nan
    samples[500] = np.inf
    with write_temp_wav(samples, 44100) as path:
        af = AudioLoader().load_audio(path)
        check("no NaN in loaded samples", np.all(np.isfinite(af.samples)))


def main():
    test_load_wav_path()
    test_load_wav_bytes()
    test_load_resamples_to_target_sr()
    test_unsupported_format_raises()
    test_missing_file_raises()
    test_very_short_audio_raises()
    test_nan_samples_clamped()
    report_and_exit()


if __name__ == "__main__":
    main()
