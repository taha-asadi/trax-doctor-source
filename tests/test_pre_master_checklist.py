"""Pre-master checklist — Phase 2C tests."""

from __future__ import annotations

from tests._common import check, report_and_exit

from mastering.delivery_requirements import analyze_delivery_requirements
from mastering.pre_master_checklist  import build_pre_master_checklist
from mastering.tonal_balance         import analyze_tonal_balance


def _audio_specific(lufs=-10.0, tp=-1.5, lr=6.0):
    return {
        "lufs_integrated":   lufs,
        "true_peak_dbtp":    tp,
        "loudness_range_lu": lr,
        "mix_balance": {
            "bass_energy_db": 0.0, "low_mid_energy_db": -2.0,
            "mid_energy_db": -3.0, "high_mid_energy_db": -1.5,
            "treble_energy_db": -5.0,
        },
    }


def _mix_report(corr=0.93, bass_wide=False, over=False,
                  curve_match=0.85):
    return {
        "dynamic_range": {
            "is_over_compressed": over,
            "crest_factor": 8.0,
            "drum_punch_score": 0.7,
        },
        "stereo_field": {
            "phase_correlation": corr,
            "is_bass_too_wide": bass_wide,
        },
        "frequency_balance": {
            "target_curve_match": curve_match,
            "band_deltas_db": {
                "bass": 0.0, "low_mid": 0.0, "mid": 0.0,
                "high_mid": 0.0, "treble": 0.0,
            },
        },
    }


def _delivery(sr=48000, fmt="wav", bit_depth=None):
    return analyze_delivery_requirements({
        "sample_rate": sr, "original_format": fmt,
        **({"bit_depth": bit_depth} if bit_depth is not None else {}),
    })


def _tonal(audio_specific):
    return analyze_tonal_balance(
        audio_specific["mix_balance"], "progressive_trance"
    ).to_dict()


def test_clean_master_mostly_ready():
    print("test_clean_master_mostly_ready")
    audio = _audio_specific(lufs=-9.0, tp=-1.5, lr=5.0)
    mix   = _mix_report()
    dr    = _delivery()
    tb    = _tonal(audio)
    items = build_pre_master_checklist(audio, mix, tb, dr, "progressive_trance")
    ready_count = sum(1 for i in items if i.status == "ready")
    critical    = sum(1 for i in items if i.status == "critical")
    check("≥ 5 checklist items emitted",
          len(items) >= 5, detail=f"got {len(items)}")
    check("majority of items are 'ready' for a clean master",
          ready_count >= len(items) // 2,
          detail=f"{ready_count}/{len(items)} ready")
    check("no critical items on clean master",
          critical == 0,
          detail=f"{critical} criticals")


def test_quiet_master_flags_levels_critical():
    print("\ntest_quiet_master_flags_levels_critical")
    audio = _audio_specific(lufs=-22.0, tp=-3.0, lr=5.0)
    mix   = _mix_report()
    dr    = _delivery()
    tb    = _tonal(audio)
    items = build_pre_master_checklist(audio, mix, tb, dr, "progressive_trance")
    levels_critical = any(i.category == "levels" and i.status == "critical"
                          for i in items)
    check("levels has critical item for -22 LUFS vs -9 target",
          levels_critical)


def test_hot_master_flags_true_peak():
    print("\ntest_hot_master_flags_true_peak")
    audio = _audio_specific(lufs=-9.0, tp=0.5, lr=5.0)
    mix   = _mix_report()
    dr    = _delivery()
    tb    = _tonal(audio)
    items = build_pre_master_checklist(audio, mix, tb, dr, "progressive_trance")
    tp_critical = any(i.category == "levels" and i.status == "critical"
                       and "true peak" in i.requirement.lower()
                       for i in items)
    check("true-peak flagged critical when 0.5 dBTP",
          tp_critical)


def test_mp3_format_flags_technical_critical():
    print("\ntest_mp3_format_flags_technical_critical")
    audio = _audio_specific()
    mix   = _mix_report()
    dr    = _delivery(fmt="mp3")
    tb    = _tonal(audio)
    items = build_pre_master_checklist(audio, mix, tb, dr, "progressive_trance")
    tech_critical = any(i.category == "technical" and i.status == "critical"
                          for i in items)
    check("technical critical when mp3 delivered as master",
          tech_critical)


def test_over_compressed_flags_dynamics_critical():
    print("\ntest_over_compressed_flags_dynamics_critical")
    audio = _audio_specific()
    mix   = _mix_report(over=True)
    dr    = _delivery()
    tb    = _tonal(audio)
    items = build_pre_master_checklist(audio, mix, tb, dr, "progressive_trance")
    dyn_critical = any(i.category == "dynamics" and i.status == "critical"
                         for i in items)
    check("dynamics critical when over-compressed",
          dyn_critical)


def test_checklist_sorted_by_status():
    print("\ntest_checklist_sorted_by_status")
    audio = _audio_specific(lufs=-22.0)
    mix   = _mix_report(over=True)
    dr    = _delivery(fmt="mp3")
    tb    = _tonal(audio)
    items = build_pre_master_checklist(audio, mix, tb, dr, "progressive_trance")
    order = {"critical": 0, "warning": 1, "ready": 2}
    positions = [order[i.status] for i in items]
    check("checklist sorted by status (critical first)",
          positions == sorted(positions))


def test_to_dict():
    print("\ntest_to_dict")
    audio = _audio_specific()
    mix   = _mix_report()
    dr    = _delivery()
    tb    = _tonal(audio)
    items = build_pre_master_checklist(audio, mix, tb, dr, "progressive_trance")
    for c in items:
        d = c.to_dict()
        for k in ("category", "status", "requirement",
                  "current_state", "action_needed"):
            check(f"item has {k}", k in d)


def main():
    test_clean_master_mostly_ready()
    test_quiet_master_flags_levels_critical()
    test_hot_master_flags_true_peak()
    test_mp3_format_flags_technical_critical()
    test_over_compressed_flags_dynamics_critical()
    test_checklist_sorted_by_status()
    test_to_dict()
    report_and_exit()


if __name__ == "__main__":
    main()
