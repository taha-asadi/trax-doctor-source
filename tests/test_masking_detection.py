"""Masking detection — Phase 2B tests.

The detector is heuristic and accepts ~30% false positive rate. Tests
focus on schema validity + behavior on edge cases rather than precision.
"""

from __future__ import annotations

import numpy as np

from tests._common         import check, report_and_exit
from tests._audio_fixtures import make_test_track, write_temp_wav

from audio_analysis.audio_loader import AudioLoader
from mixing.masking_detection    import detect_masking, MaskingIssue


def test_returns_list():
    print("test_returns_list")
    samples = make_test_track(stereo=False, duration=10.0)
    with write_temp_wav(samples, 44100) as path:
        audio = AudioLoader().load_audio(path)
        issues = detect_masking(audio)
    check("detect_masking returns a list", isinstance(issues, list))


def test_issue_schema():
    print("\ntest_issue_schema")
    samples = make_test_track(stereo=False, duration=10.0)
    with write_temp_wav(samples, 44100) as path:
        audio = AudioLoader().load_audio(path)
        issues = detect_masking(audio)
    for m in issues:
        check("issue is MaskingIssue", isinstance(m, MaskingIssue))
        check("frequency_range_hz is (lo, hi)",
              isinstance(m.frequency_range_hz, tuple) and len(m.frequency_range_hz) == 2)
        check("frequency_range ordered (lo<=hi)",
              m.frequency_range_hz[0] < m.frequency_range_hz[1])
        check("severity is one of severe/moderate/minor",
              m.severity in ("severe", "moderate", "minor"))
        check("suggestion non-empty",
              isinstance(m.suggestion, str) and len(m.suggestion) > 20)


def test_severity_ordering():
    print("\ntest_severity_ordering")
    # Build a track with chronic energy in the kick_bass band by sustaining
    # a 60 Hz sine — this should trigger buildup detection.
    sr = 44100
    t = np.linspace(0, 10.0, int(sr * 10.0), endpoint=False)
    sustained_60hz = 0.6 * np.sin(2 * np.pi * 60 * t).astype(np.float32)
    with write_temp_wav(sustained_60hz, sr) as path:
        audio = AudioLoader().load_audio(path)
        issues = detect_masking(audio)
    if len(issues) >= 2:
        severities = ["severe", "moderate", "minor"]
        positions = [severities.index(i.severity) for i in issues]
        check("issues sorted by severity (severe first)",
              positions == sorted(positions))


def test_to_dict():
    print("\ntest_to_dict")
    samples = make_test_track(stereo=False, duration=8.0)
    with write_temp_wav(samples, 44100) as path:
        audio = AudioLoader().load_audio(path)
        issues = detect_masking(audio)
    for m in issues:
        d = m.to_dict()
        for k in ("masked_element", "masking_element", "frequency_range_hz",
                  "severity", "suggestion"):
            check(f"to_dict has {k}", k in d)


def test_empty_audio_returns_empty_list():
    print("\ntest_empty_audio_returns_empty_list")
    from audio_analysis.audio_loader import AudioFile
    # Construct a degenerate AudioFile with very short samples.
    af = AudioFile(
        samples=np.zeros(100, dtype=np.float32),
        sample_rate=44100,
        duration_seconds=100 / 44100,
        original_format="wav",
        bit_depth=None,
        is_stereo_source=False,
    )
    issues = detect_masking(af)
    check("very short audio returns empty list",
          isinstance(issues, list) and len(issues) == 0)


def main():
    test_returns_list()
    test_issue_schema()
    test_severity_ordering()
    test_to_dict()
    test_empty_audio_returns_empty_list()
    report_and_exit()


if __name__ == "__main__":
    main()
