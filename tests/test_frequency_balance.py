"""Frequency balance evaluator — Phase 2B tests."""

from __future__ import annotations

from tests._common import check, report_and_exit

from mixing.frequency_balance import analyze_frequency_balance


def _spectral(bass, low_mid, mid, high_mid, treble):
    return {
        "bass_energy_db":     bass,
        "low_mid_energy_db":  low_mid,
        "mid_energy_db":      mid,
        "high_mid_energy_db": high_mid,
        "treble_energy_db":   treble,
    }


def test_on_target_balance():
    print("test_on_target_balance")
    # progressive_trance profile is bass=0, low_mid=-3, mid=-2, high_mid=-4, treble=-8
    fb = analyze_frequency_balance(
        _spectral(0.0, -3.0, -2.0, -4.0, -8.0), "progressive_trance")
    check("all bands good when on target",
          fb.bass_balance == "good" and fb.low_mid_balance == "good"
          and fb.mid_balance == "good" and fb.high_mid_balance == "good"
          and fb.treble_balance == "good")
    check("tilt = balanced", fb.overall_tilt == "balanced")
    check("target_curve_match ≈ 1.0", fb.target_curve_match >= 0.98)
    check("no insights when on target",
          len(fb.insights) == 0,
          detail=f"got {len(fb.insights)} insights")


def test_muddy_detection():
    print("\ntest_muddy_detection")
    # bump low_mid +6 dB above target
    fb = analyze_frequency_balance(
        _spectral(0.0, 3.0, -2.0, -4.0, -8.0), "progressive_trance")
    check("low_mid_balance = muddy",
          fb.low_mid_balance == "muddy",
          detail=f"got {fb.low_mid_balance}")
    check("muddy insight produced",
          any("muddy" in i.lower() for i in fb.insights))
    check("suggestion mentions cut around 250 or 300",
          any("250" in s or "300" in s or "cut" in s.lower()
              for s in fb.suggestions))


def test_harsh_detection():
    print("\ntest_harsh_detection")
    # high_mid +5 dB above target
    fb = analyze_frequency_balance(
        _spectral(0.0, -3.0, -2.0, 1.0, -8.0), "progressive_trance")
    check("high_mid_balance = harsh",
          fb.high_mid_balance == "harsh",
          detail=f"got {fb.high_mid_balance}")


def test_dark_tilt_detection():
    print("\ntest_dark_tilt_detection")
    fb = analyze_frequency_balance(
        _spectral(0.0, 5.0, -2.0, -10.0, -15.0), "progressive_trance")
    check("tilt = dark", fb.overall_tilt == "dark",
          detail=f"got {fb.overall_tilt}")


def test_bright_tilt_detection():
    print("\ntest_bright_tilt_detection")
    fb = analyze_frequency_balance(
        _spectral(-10.0, -8.0, 0.0, 3.0, 0.0), "progressive_trance")
    check("tilt = bright", fb.overall_tilt == "bright",
          detail=f"got {fb.overall_tilt}")


def test_band_deltas_signed():
    print("\ntest_band_deltas_signed")
    fb = analyze_frequency_balance(
        _spectral(0.0, 0.0, -2.0, -4.0, -8.0), "progressive_trance")
    # low_mid target = -3, user = 0 → delta = +3
    check("low_mid delta ≈ +3.0",
          abs(fb.band_deltas_db["low_mid"] - 3.0) < 0.1,
          detail=f"got {fb.band_deltas_db['low_mid']}")


def test_to_dict():
    print("\ntest_to_dict")
    fb = analyze_frequency_balance(
        _spectral(0.0, 0.0, 0.0, 0.0, 0.0), "trance")
    d = fb.to_dict()
    for k in ("bass_balance", "low_mid_balance", "mid_balance",
              "high_mid_balance", "treble_balance", "overall_tilt",
              "target_curve_match", "band_deltas_db", "insights", "suggestions"):
        check(f"to_dict has {k}", k in d)


def main():
    test_on_target_balance()
    test_muddy_detection()
    test_harsh_detection()
    test_dark_tilt_detection()
    test_bright_tilt_detection()
    test_band_deltas_signed()
    test_to_dict()
    report_and_exit()


if __name__ == "__main__":
    main()
