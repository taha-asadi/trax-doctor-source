"""Genre signature definitions — Phase 2A.2 tests."""

from __future__ import annotations

from tests._common import check, report_and_exit

from analysis.genre_signatures import (
    GENRE_SIGNATURES, get_signature, is_in_signature_range,
)


# All 19 KB genres
ALL_GENRES = {
    "ambient", "big_room_edm", "dance_pop", "deep_house",
    "disco_house", "driving_techno", "edm_general", "eurodance",
    "future_bass", "future_rave_mainstage", "lo-fi_hip_hop",
    "melodic_techno", "peak_time_techno", "progressive_trance",
    "reggaeton", "synthwave", "tech_house", "techno", "trance",
}


def test_schema_validation():
    print("test_schema_validation")
    for genre, sigs in GENRE_SIGNATURES.items():
        check(f"{genre}: known KB genre", genre in ALL_GENRES)
        for dim_key, entry in sigs.items():
            for required in ("is_signature", "ideal_range", "description", "dimension_key"):
                check(f"{genre}/{dim_key} has {required}",
                      required in entry)
            check(f"{genre}/{dim_key} ideal_range is (lo, hi)",
                  isinstance(entry["ideal_range"], tuple) and len(entry["ideal_range"]) == 2)
            lo, hi = entry["ideal_range"]
            check(f"{genre}/{dim_key} ideal_range ordered (lo<=hi)",
                  lo <= hi, detail=f"({lo}, {hi})")
            check(f"{genre}/{dim_key} description non-empty",
                  isinstance(entry["description"], str) and len(entry["description"]) > 20)
            check(f"{genre}/{dim_key} dimension_key matches outer key",
                  entry["dimension_key"] == dim_key)


def test_get_signature_for_known():
    print("\ntest_get_signature_for_known")
    sig = get_signature("progressive_trance", "harmonic_stagnation")
    check("known signature returned", sig is not None)
    check("signature is_signature=True",
          sig is not None and sig.get("is_signature") is True)


def test_get_signature_for_unknown():
    print("\ntest_get_signature_for_unknown")
    check("unknown genre returns None",
          get_signature("nonsense", "harmonic_stagnation") is None)
    check("unknown dim returns None",
          get_signature("progressive_trance", "nonsense_dim") is None)


def test_is_in_signature_range_inside():
    print("\ntest_is_in_signature_range_inside")
    # progressive_trance.harmonic_stagnation ideal_range = (0.55, 0.85)
    check("0.68 is in signature range",
          is_in_signature_range("progressive_trance", "harmonic_stagnation", 0.68))
    check("0.55 (boundary) is in signature range",
          is_in_signature_range("progressive_trance", "harmonic_stagnation", 0.55))
    check("0.85 (boundary) is in signature range",
          is_in_signature_range("progressive_trance", "harmonic_stagnation", 0.85))


def test_is_in_signature_range_outside():
    print("\ntest_is_in_signature_range_outside")
    check("0.30 is OUTSIDE signature range",
          not is_in_signature_range("progressive_trance", "harmonic_stagnation", 0.30))
    check("0.95 is OUTSIDE signature range",
          not is_in_signature_range("progressive_trance", "harmonic_stagnation", 0.95))


def test_non_signature_dimension_returns_false():
    print("\ntest_non_signature_dimension_returns_false")
    # progressive_trance.bass_syncopation has is_signature=False — should
    # never return True from is_in_signature_range even when in band.
    check("bass_syncopation never flagged as signature for prog_trance",
          not is_in_signature_range("progressive_trance", "bass_syncopation", 0.7))


def test_genre_coverage():
    print("\ntest_genre_coverage")
    # We don't require every genre to have signatures, but the major
    # electronic genres should.
    important = {"progressive_trance", "trance", "techno", "melodic_techno",
                 "deep_house", "tech_house", "big_room_edm",
                 "future_rave_mainstage", "future_bass", "synthwave",
                 "lo-fi_hip_hop", "ambient"}
    for g in important:
        check(f"{g} has at least one signature entry",
              g in GENRE_SIGNATURES and len(GENRE_SIGNATURES[g]) > 0)


def main():
    test_schema_validation()
    test_get_signature_for_known()
    test_get_signature_for_unknown()
    test_is_in_signature_range_inside()
    test_is_in_signature_range_outside()
    test_non_signature_dimension_returns_false()
    test_genre_coverage()
    report_and_exit()


if __name__ == "__main__":
    main()
