"""Delivery requirements — Phase 2C tests."""

from __future__ import annotations

from tests._common import check, report_and_exit

from mastering.delivery_requirements import analyze_delivery_requirements


def test_wav_44k_ok():
    print("test_wav_44k_ok")
    dr = analyze_delivery_requirements({
        "sample_rate": 44100, "original_format": "wav",
    })
    check("sample_rate_ok", dr.sample_rate_ok)
    check("file_format_appropriate", dr.file_format_appropriate)
    check("bit_depth_ok = None (not detected)", dr.bit_depth_ok is None)


def test_low_sample_rate_fails():
    print("\ntest_low_sample_rate_fails")
    dr = analyze_delivery_requirements({
        "sample_rate": 22050, "original_format": "wav",
    })
    check("sample_rate_ok = False", not dr.sample_rate_ok)
    check("suggestion mentions 44.1 or 48",
          any("44.1" in s or "48" in s for s in dr.suggestions))


def test_mp3_format_fails():
    print("\ntest_mp3_format_fails")
    dr = analyze_delivery_requirements({
        "sample_rate": 44100, "original_format": "mp3",
    })
    check("file_format_appropriate = False", not dr.file_format_appropriate)
    check("suggestion mentions wav or flac",
          any(("wav" in s.lower() or "flac" in s.lower()) for s in dr.suggestions))


def test_flac_format_ok():
    print("\ntest_flac_format_ok")
    dr = analyze_delivery_requirements({
        "sample_rate": 48000, "original_format": "flac",
    })
    check("flac is appropriate", dr.file_format_appropriate)


def test_known_bit_depth_24():
    print("\ntest_known_bit_depth_24")
    dr = analyze_delivery_requirements({
        "sample_rate": 48000, "original_format": "wav", "bit_depth": 24,
    })
    check("bit_depth_ok = True", dr.bit_depth_ok is True)


def test_known_bit_depth_8_fails():
    print("\ntest_known_bit_depth_8_fails")
    dr = analyze_delivery_requirements({
        "sample_rate": 48000, "original_format": "wav", "bit_depth": 8,
    })
    check("bit_depth_ok = False", dr.bit_depth_ok is False)


def test_metadata_and_isrc_not_verifiable_yet():
    print("\ntest_metadata_and_isrc_not_verifiable_yet")
    dr = analyze_delivery_requirements({
        "sample_rate": 48000, "original_format": "wav",
    })
    check("embedded_metadata_present = False (not yet verified)",
          dr.embedded_metadata_present is False)
    check("isrc_present = False (not yet verified)",
          dr.isrc_present is False)


def test_to_dict():
    print("\ntest_to_dict")
    dr = analyze_delivery_requirements({
        "sample_rate": 44100, "original_format": "wav",
    })
    d = dr.to_dict()
    for k in ("sample_rate_ok", "sample_rate", "bit_depth_ok",
              "bit_depth", "file_format_appropriate", "file_format",
              "embedded_metadata_present", "isrc_present",
              "suggestions", "notes"):
        check(f"to_dict has {k}", k in d)


def main():
    test_wav_44k_ok()
    test_low_sample_rate_fails()
    test_mp3_format_fails()
    test_flac_format_ok()
    test_known_bit_depth_24()
    test_known_bit_depth_8_fails()
    test_metadata_and_isrc_not_verifiable_yet()
    test_to_dict()
    report_and_exit()


if __name__ == "__main__":
    main()
