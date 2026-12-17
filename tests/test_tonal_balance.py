"""Tonal balance — Phase 2C tests."""

from __future__ import annotations

from tests._common import check, report_and_exit

from mastering.tonal_balance import analyze_tonal_balance


def _spectral(bass, low_mid, mid, high_mid, treble):
    return {
        "bass_energy_db":     bass,
        "low_mid_energy_db":  low_mid,
        "mid_energy_db":      mid,
        "high_mid_energy_db": high_mid,
        "treble_energy_db":   treble,
    }


def test_on_target_balance_translates():
    print("test_on_target_balance_translates")
    # Curve matching the electronic_master reference roughly
    tb = analyze_tonal_balance(
        _spectral(0.0, -2.0, -3.0, -1.5, -5.0), "progressive_trance"
    )
    check("estimated_translation_score > 0.5",
          tb.estimated_translation_score > 0.5,
          detail=f"got {tb.estimated_translation_score}")


def test_returns_all_reference_deltas():
    print("\ntest_returns_all_reference_deltas")
    tb = analyze_tonal_balance(_spectral(0,0,0,0,0), "progressive_trance")
    for attr in ("delta_from_pop_master", "delta_from_electronic_master",
                 "delta_from_acoustic_master", "delta_from_hip_hop_master",
                 "delta_from_genre_typical"):
        d = getattr(tb, attr)
        check(f"{attr} populated", isinstance(d, dict) and len(d) == 6)


def test_identifies_best_match():
    print("\ntest_identifies_best_match")
    tb = analyze_tonal_balance(_spectral(0,0,0,0,0), "progressive_trance")
    check("reference_curve is one of the 4 references",
          tb.reference_curve in
          ("pop_master", "electronic_master", "acoustic_master", "hip_hop_master"))


def test_translation_flag_for_very_off_curve():
    print("\ntest_translation_flag_for_very_off_curve")
    # Very dark master (lots of bass, no treble)
    tb = analyze_tonal_balance(_spectral(0,0,-15,-25,-30), "progressive_trance")
    check("is_translation_friendly = False for extreme curve",
          tb.is_translation_friendly is False)
    check("translation_score reduced",
          tb.estimated_translation_score < 0.7)


def test_insights_and_suggestions():
    print("\ntest_insights_and_suggestions")
    tb = analyze_tonal_balance(_spectral(0,0,-15,-25,-30), "progressive_trance")
    check("at least 1 insight produced",
          len(tb.insights) >= 1)
    check("at least 1 suggestion when curve is off",
          len(tb.suggestions) >= 1)


def test_to_dict():
    print("\ntest_to_dict")
    tb = analyze_tonal_balance(_spectral(0,0,0,0,0), "trance")
    d = tb.to_dict()
    for k in ("reference_curve", "delta_from_pop_master",
              "delta_from_electronic_master", "delta_from_acoustic_master",
              "delta_from_hip_hop_master", "delta_from_genre_typical",
              "is_translation_friendly", "estimated_translation_score",
              "insights", "suggestions"):
        check(f"to_dict has {k}", k in d)


def main():
    test_on_target_balance_translates()
    test_returns_all_reference_deltas()
    test_identifies_best_match()
    test_translation_flag_for_very_off_curve()
    test_insights_and_suggestions()
    test_to_dict()
    report_and_exit()


if __name__ == "__main__":
    main()
