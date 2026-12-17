"""GENRE_MIX_TARGETS schema validation — Phase 2B."""

from __future__ import annotations

from tests._common import check, report_and_exit

from mixing.genre_mix_targets import (
    GENRE_MIX_TARGETS, get_band_profile, get_genre_mix_targets,
)


_REQUIRED_FIELDS = {
    "target_lufs", "target_crest_factor_db", "target_loudness_range_lu",
    "bass_dominance_target", "low_to_high_ratio_target",
    "bass_mono_threshold_hz", "typical_compression_amount",
    "typical_eq_curve", "kick_punch_target", "treble_air_target",
}

# All 19 KB genres + the edm_general fallback
_EXPECTED_GENRES = {
    "ambient", "big_room_edm", "dance_pop", "deep_house",
    "disco_house", "driving_techno", "edm_general", "eurodance",
    "future_bass", "future_rave_mainstage", "lo-fi_hip_hop",
    "melodic_techno", "peak_time_techno", "progressive_trance",
    "reggaeton", "synthwave", "tech_house", "techno", "trance",
}


def test_all_genres_present():
    print("test_all_genres_present")
    missing = _EXPECTED_GENRES - set(GENRE_MIX_TARGETS.keys())
    check("every known genre has a target entry",
          not missing, detail=f"missing: {sorted(missing)}")


def test_required_fields():
    print("\ntest_required_fields")
    for g, entry in GENRE_MIX_TARGETS.items():
        missing = _REQUIRED_FIELDS - set(entry.keys())
        check(f"{g} has all required fields",
              not missing, detail=f"missing: {sorted(missing)}")


def test_target_lufs_realistic():
    print("\ntest_target_lufs_realistic")
    for g, entry in GENRE_MIX_TARGETS.items():
        t = entry["target_lufs"]
        check(f"{g} LUFS in [-18, -7]",
              -18.0 <= t <= -7.0, detail=f"got {t}")


def test_loudness_range_realistic():
    print("\ntest_loudness_range_realistic")
    for g, entry in GENRE_MIX_TARGETS.items():
        lr = entry["target_loudness_range_lu"]
        check(f"{g} LR in [3, 15]",
              3.0 <= lr <= 15.0, detail=f"got {lr}")


def test_kick_punch_in_range():
    print("\ntest_kick_punch_in_range")
    for g, entry in GENRE_MIX_TARGETS.items():
        v = entry["kick_punch_target"]
        check(f"{g} kick_punch in [0, 1]",
              0.0 <= v <= 1.0, detail=f"got {v}")


def test_band_profile_for_every_genre():
    print("\ntest_band_profile_for_every_genre")
    for g in _EXPECTED_GENRES:
        p = get_band_profile(g)
        for band in ("bass", "low_mid", "mid", "high_mid", "treble"):
            check(f"{g} band profile has {band}", band in p)
        # Loudest band should be 0 dB or close to it
        max_db = max(p.values())
        check(f"{g} band profile peak ≈ 0 dB",
              -2.0 <= max_db <= 2.0, detail=f"peak={max_db}")


def test_unknown_genre_fallback():
    print("\ntest_unknown_genre_fallback")
    targets = get_genre_mix_targets("not_a_real_genre")
    check("unknown genre falls back to edm_general", targets is not None)
    check("fallback has target_lufs", "target_lufs" in (targets or {}))


def main():
    test_all_genres_present()
    test_required_fields()
    test_target_lufs_realistic()
    test_loudness_range_realistic()
    test_kick_punch_in_range()
    test_band_profile_for_every_genre()
    test_unknown_genre_fallback()
    report_and_exit()


if __name__ == "__main__":
    main()
