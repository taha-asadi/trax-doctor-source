"""GENRE_MASTER_TARGETS schema validation — Phase 2C."""

from __future__ import annotations

from tests._common import check, report_and_exit

from mastering.genre_master_targets import (
    GENRE_MASTER_TARGETS, REFERENCE_CURVES, STREAMING_PLATFORM_TARGETS,
    get_genre_master_targets,
)


_REQUIRED_FIELDS = {
    "target_lufs_integrated", "target_lufs_short_term",
    "target_true_peak_dbtp", "target_dynamic_range_lu",
    "tonal_balance_target", "transient_target",
    "expected_character", "spectral_signature",
}

_EXPECTED_GENRES = {
    "ambient", "big_room_edm", "dance_pop", "deep_house",
    "disco_house", "driving_techno", "edm_general", "eurodance",
    "future_bass", "future_rave_mainstage", "lo-fi_hip_hop",
    "melodic_techno", "peak_time_techno", "progressive_trance",
    "reggaeton", "synthwave", "tech_house", "techno", "trance",
}

_EXPECTED_BANDS = {
    "20-100Hz", "100-300Hz", "300-1000Hz",
    "1000-3000Hz", "3000-10000Hz", "10000-20000Hz",
}


def test_all_genres_present():
    print("test_all_genres_present")
    missing = _EXPECTED_GENRES - set(GENRE_MASTER_TARGETS.keys())
    check("every known genre has a master-target entry",
          not missing, detail=f"missing: {sorted(missing)}")


def test_required_fields():
    print("\ntest_required_fields")
    for g, entry in GENRE_MASTER_TARGETS.items():
        missing = _REQUIRED_FIELDS - set(entry.keys())
        check(f"{g} has all required fields",
              not missing, detail=f"missing: {sorted(missing)}")


def test_target_lufs_realistic():
    print("\ntest_target_lufs_realistic")
    for g, entry in GENRE_MASTER_TARGETS.items():
        v = entry["target_lufs_integrated"]
        check(f"{g} LUFS in [-18, -7]",
              -18.0 <= v <= -7.0, detail=f"got {v}")


def test_transient_target_valid():
    print("\ntest_transient_target_valid")
    valid = {"preserved", "softened", "smashed"}
    for g, entry in GENRE_MASTER_TARGETS.items():
        check(f"{g} transient_target in {valid}",
              entry["transient_target"] in valid,
              detail=f"got {entry['transient_target']}")


def test_spectral_signature_bands():
    print("\ntest_spectral_signature_bands")
    for g, entry in GENRE_MASTER_TARGETS.items():
        sig = entry["spectral_signature"]
        missing_bands = _EXPECTED_BANDS - set(sig.keys())
        check(f"{g} spectral_signature has all 6 bands",
              not missing_bands, detail=f"missing: {sorted(missing_bands)}")
        for band, db in sig.items():
            check(f"{g}.{band} dB value in [-15, +5]",
                  -15.0 <= db <= 5.0, detail=f"got {db}")


def test_unknown_genre_fallback():
    print("\ntest_unknown_genre_fallback")
    t = get_genre_master_targets("not_a_real_genre")
    check("unknown genre falls back to edm_general", t is not None)
    check("fallback has target_lufs_integrated",
          "target_lufs_integrated" in (t or {}))


def test_reference_curves_complete():
    print("\ntest_reference_curves_complete")
    expected = {"pop_master", "electronic_master",
                "acoustic_master", "hip_hop_master"}
    missing = expected - set(REFERENCE_CURVES.keys())
    check("all 4 reference curves defined",
          not missing, detail=f"missing: {sorted(missing)}")
    for name, curve in REFERENCE_CURVES.items():
        missing_bands = _EXPECTED_BANDS - set(curve.keys())
        check(f"{name} has all 6 bands",
              not missing_bands, detail=f"missing: {sorted(missing_bands)}")


def test_streaming_platforms_complete():
    print("\ntest_streaming_platforms_complete")
    expected = {"spotify", "apple_music", "youtube", "tidal", "soundcloud"}
    missing = expected - set(STREAMING_PLATFORM_TARGETS.keys())
    check("all 5 streaming platforms defined",
          not missing, detail=f"missing: {sorted(missing)}")
    for p, cfg in STREAMING_PLATFORM_TARGETS.items():
        for k in ("target_lufs", "target_dbtp", "normalization"):
            check(f"{p} has {k}", k in cfg)


def main():
    test_all_genres_present()
    test_required_fields()
    test_target_lufs_realistic()
    test_transient_target_valid()
    test_spectral_signature_bands()
    test_unknown_genre_fallback()
    test_reference_curves_complete()
    test_streaming_platforms_complete()
    report_and_exit()


if __name__ == "__main__":
    main()
