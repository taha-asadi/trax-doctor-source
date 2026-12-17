"""Master character — Phase 2C tests."""

from __future__ import annotations

from tests._common import check, report_and_exit

from mastering.master_character import analyze_master_character


def _audio_specific(lufs=-10.0, lr=6.0):
    return {"lufs_integrated": lufs, "loudness_range_lu": lr,
            "mix_balance": {}}


def _mix_report(crest=8.0, punch=0.7, band_deltas=None):
    return {
        "dynamic_range": {
            "crest_factor": crest, "drum_punch_score": punch,
        },
        "frequency_balance": {
            "band_deltas_db": band_deltas or {
                "bass": 0.0, "low_mid": 0.0, "mid": 0.0,
                "high_mid": 0.0, "treble": 0.0,
            },
        },
    }


def test_punchy_and_loud_label():
    print("test_punchy_and_loud_label")
    mc = analyze_master_character(
        _audio_specific(lufs=-9.0),
        _mix_report(crest=10.0, punch=0.85),
        "progressive_trance",
    )
    check("character contains 'punchy' or 'loud'",
          "punchy" in mc.descriptive_character.lower() or
          "loud" in mc.descriptive_character.lower(),
          detail=f"got {mc.descriptive_character!r}")


def test_quiet_master_low_perceived_loudness():
    print("\ntest_quiet_master_low_perceived_loudness")
    mc = analyze_master_character(
        _audio_specific(lufs=-22.0), _mix_report(),
        "progressive_trance",
    )
    check("perceived_loudness ≤ 0.1 for -22 LUFS",
          mc.perceived_loudness <= 0.1,
          detail=f"got {mc.perceived_loudness}")
    check("insight mentions low loudness",
          any("loudness" in i.lower() for i in mc.insights))


def test_metrics_in_range():
    print("\ntest_metrics_in_range")
    mc = analyze_master_character(
        _audio_specific(), _mix_report(), "progressive_trance",
    )
    for attr in ("perceived_loudness", "dynamic_density",
                 "transient_preservation", "bass_extension",
                 "high_air", "estimated_genre_match"):
        v = getattr(mc, attr)
        check(f"{attr} in [0, 1]", 0.0 <= v <= 1.0,
              detail=f"got {v}")


def test_descriptive_character_label_well_formed():
    print("\ntest_descriptive_character_label_well_formed")
    mc = analyze_master_character(
        _audio_specific(), _mix_report(), "progressive_trance",
    )
    check("descriptive_character is a string",
          isinstance(mc.descriptive_character, str) and len(mc.descriptive_character) >= 5)
    check("contains 'and' (two-part label)",
          "and" in mc.descriptive_character.lower(),
          detail=f"got {mc.descriptive_character!r}")


def test_genre_match_score_finite():
    print("\ntest_genre_match_score_finite")
    mc = analyze_master_character(
        _audio_specific(), _mix_report(), "progressive_trance",
    )
    check("genre_match in [0, 1]",
          0.0 <= mc.estimated_genre_match <= 1.0,
          detail=f"got {mc.estimated_genre_match}")


def test_to_dict():
    print("\ntest_to_dict")
    mc = analyze_master_character(
        _audio_specific(), _mix_report(), "trance",
    )
    d = mc.to_dict()
    for k in ("perceived_loudness", "dynamic_density",
              "transient_preservation", "bass_extension", "high_air",
              "estimated_genre_match", "descriptive_character",
              "insights", "suggestions"):
        check(f"to_dict has {k}", k in d)


def main():
    test_punchy_and_loud_label()
    test_quiet_master_low_perceived_loudness()
    test_metrics_in_range()
    test_descriptive_character_label_well_formed()
    test_genre_match_score_finite()
    test_to_dict()
    report_and_exit()


if __name__ == "__main__":
    main()
