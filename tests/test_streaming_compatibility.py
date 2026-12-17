"""Streaming compatibility — Phase 2C tests."""

from __future__ import annotations

from tests._common import check, report_and_exit

from mastering.streaming_compatibility import (
    PlatformResult, StreamingCompatibility, analyze_streaming_compatibility,
)


def test_master_at_spotify_target_is_compatible():
    print("test_master_at_spotify_target_is_compatible")
    sc = analyze_streaming_compatibility(current_lufs=-14.0, true_peak_dbtp=-1.5)
    check("spotify is compatible at -14 LUFS / -1.5 dBTP",
          sc.spotify_compatible.is_compatible)
    check("delta ≈ 0",
          abs(sc.spotify_compatible.delta_lu) < 0.5)
    check("not normalized",
          not sc.spotify_compatible.will_be_normalized)
    check("best_fit is spotify (or another -14 platform)",
          sc.overall_best_fit in ("spotify", "youtube", "tidal"))


def test_hot_master_loses_dynamics_on_spotify():
    print("\ntest_hot_master_loses_dynamics_on_spotify")
    # -8 LUFS is 6 LU hotter than Spotify's -14 target
    sc = analyze_streaming_compatibility(current_lufs=-8.0, true_peak_dbtp=-1.0)
    check("spotify will normalize", sc.spotify_compatible.will_be_normalized)
    check("spotify will lose dynamics",
          sc.spotify_compatible.will_lose_dynamics)
    check("spotify not compatible", not sc.spotify_compatible.is_compatible)


def test_quiet_master_normalized_up():
    print("\ntest_quiet_master_normalized_up")
    sc = analyze_streaming_compatibility(current_lufs=-20.0, true_peak_dbtp=-3.0)
    check("delta < -5 LU for quiet master",
          sc.spotify_compatible.delta_lu < -5.0)
    check("spotify will normalize", sc.spotify_compatible.will_be_normalized)
    check("won't lose dynamics (quiet doesn't trigger limiter)",
          not sc.spotify_compatible.will_lose_dynamics)


def test_soundcloud_doesnt_normalize():
    print("\ntest_soundcloud_doesnt_normalize")
    # Quiet master vs SoundCloud's -9 target
    sc = analyze_streaming_compatibility(current_lufs=-20.0, true_peak_dbtp=-3.0)
    check("soundcloud will NOT normalize (per platform setting)",
          not sc.soundcloud_compatible.will_be_normalized)
    check("recommendation mentions doesn't normalize",
          "doesn't normalize" in sc.soundcloud_compatible.recommendation.lower()
          or "won't normalize" in sc.soundcloud_compatible.recommendation.lower())


def test_true_peak_warning_when_over_ceiling():
    print("\ntest_true_peak_warning_when_over_ceiling")
    sc = analyze_streaming_compatibility(current_lufs=-14.0, true_peak_dbtp=0.0)
    check("not compatible when peak above -1 dBTP",
          not sc.spotify_compatible.is_compatible)
    check("recommendation mentions inter-sample or true-peak",
          any(t in sc.spotify_compatible.recommendation.lower()
              for t in ("inter-sample", "true-peak", "true peak")))


def test_best_fit_picks_closest_platform():
    print("\ntest_best_fit_picks_closest_platform")
    # -16 LUFS sits exactly at Apple Music target
    sc = analyze_streaming_compatibility(current_lufs=-16.0, true_peak_dbtp=-1.5)
    check("best_fit = apple_music when at -16 LUFS",
          sc.overall_best_fit == "apple_music",
          detail=f"got {sc.overall_best_fit}")


def test_insights_summarize_compatible_platforms():
    print("\ntest_insights_summarize_compatible_platforms")
    sc = analyze_streaming_compatibility(current_lufs=-14.0, true_peak_dbtp=-1.5)
    check("insight mentions which platforms are compatible",
          any("compatible" in i.lower() for i in sc.insights))


def test_to_dict():
    print("\ntest_to_dict")
    sc = analyze_streaming_compatibility(current_lufs=-14.0, true_peak_dbtp=-1.5)
    d = sc.to_dict()
    for k in ("spotify_compatible", "apple_music_compatible",
              "youtube_compatible", "tidal_compatible",
              "soundcloud_compatible", "overall_best_fit",
              "insights", "suggestions"):
        check(f"to_dict has {k}", k in d)


def main():
    test_master_at_spotify_target_is_compatible()
    test_hot_master_loses_dynamics_on_spotify()
    test_quiet_master_normalized_up()
    test_soundcloud_doesnt_normalize()
    test_true_peak_warning_when_over_ceiling()
    test_best_fit_picks_closest_platform()
    test_insights_summarize_compatible_platforms()
    test_to_dict()
    report_and_exit()


if __name__ == "__main__":
    main()
