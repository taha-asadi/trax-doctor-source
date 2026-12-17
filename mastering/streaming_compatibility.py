"""Streaming-platform compatibility analyzer — Phase 2C.

For each major platform (Spotify / Apple Music / YouTube / Tidal /
SoundCloud), determines whether the user's master will:
  - play at the platform's intended loudness without normalization
  - get turned down (or rarely, up) by the platform
  - lose dynamics from platform-side limiting (only Spotify limits hot
    masters when normalization is off)

Each platform produces a PlatformResult with a specific recommendation.
The orchestrator MasteringAnalysis picks an `overall_best_fit` — the
platform whose target the user's master matches closest.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from mastering.genre_master_targets import STREAMING_PLATFORM_TARGETS


# Tolerance band: within ±1 LU of the platform target = "matches the
# platform's normalization target". Outside that, the platform will
# adjust playback by delta_lu (negative = turn down, positive = turn up).
_PLATFORM_TOLERANCE_LU = 1.0


@dataclass
class PlatformResult:
    platform:                str
    is_compatible:           bool
    target_lufs:             float
    current_lufs:            float
    delta_lu:                float           # current - target
    will_be_normalized:      bool
    will_lose_dynamics:      bool
    recommendation:          str

    def to_dict(self) -> dict:
        return {
            "platform":            self.platform,
            "is_compatible":       self.is_compatible,
            "target_lufs":         self.target_lufs,
            "current_lufs":        self.current_lufs,
            "delta_lu":            self.delta_lu,
            "will_be_normalized":  self.will_be_normalized,
            "will_lose_dynamics":  self.will_lose_dynamics,
            "recommendation":      self.recommendation,
        }


@dataclass
class StreamingCompatibility:
    spotify_compatible:      PlatformResult
    apple_music_compatible:  PlatformResult
    youtube_compatible:      PlatformResult
    tidal_compatible:        PlatformResult
    soundcloud_compatible:   PlatformResult
    overall_best_fit:        str
    insights:                list[str] = field(default_factory=list)
    suggestions:             list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "spotify_compatible":     self.spotify_compatible.to_dict(),
            "apple_music_compatible": self.apple_music_compatible.to_dict(),
            "youtube_compatible":     self.youtube_compatible.to_dict(),
            "tidal_compatible":       self.tidal_compatible.to_dict(),
            "soundcloud_compatible":  self.soundcloud_compatible.to_dict(),
            "overall_best_fit":       self.overall_best_fit,
            "insights":               list(self.insights),
            "suggestions":            list(self.suggestions),
        }


def _platform_recommendation(platform: str, delta_lu: float,
                                will_be_normalized: bool,
                                will_lose_dynamics: bool,
                                target_dbtp: float, true_peak_dbtp: float,
                                ) -> str:
    """Compose a specific recommendation per platform."""
    name = platform.replace("_", " ").title()
    parts: list[str] = []

    if abs(delta_lu) <= _PLATFORM_TOLERANCE_LU:
        parts.append(f"{name}: master lands inside the platform's target window.")
    elif delta_lu > _PLATFORM_TOLERANCE_LU:
        # Hotter than target → platform turns down
        parts.append(
            f"{name} will turn the master DOWN by ~{delta_lu:.1f} dB. "
            f"The audible result is your master playing at the platform's "
            f"target loudness, but the perceived punch you mixed in disappears."
        )
        if will_lose_dynamics:
            parts.append(
                "Worse — Spotify also engages a soft-limiter on hot masters "
                "when normalization is off. Pull the master back to within "
                "±1 dB of the platform target to keep your transient design."
            )
    else:
        # Quieter than target → platform turns up (or doesn't, for non-normalizing)
        if platform == "soundcloud":
            parts.append(
                f"{name} doesn't normalize playback. Your master will sound "
                f"~{abs(delta_lu):.1f} dB quieter than tracks mastered to "
                f"-9 LUFS on the platform."
            )
        else:
            parts.append(
                f"{name} will turn the master UP by ~{abs(delta_lu):.1f} dB to "
                f"hit its target. Quieter masters can be normalized up cleanly, "
                f"but the perceived loudness still reads as 'less impact'."
            )

    # True-peak ceiling check
    if true_peak_dbtp > target_dbtp:
        parts.append(
            f"True peak ({true_peak_dbtp:.1f} dBTP) exceeds the {target_dbtp:.0f} dBTP "
            f"ceiling — enable true-peak limiting on the master to prevent "
            f"inter-sample clipping when {name} converts to lossy."
        )
    return " ".join(parts)


def _build_platform_result(platform: str,
                              current_lufs: float,
                              true_peak_dbtp: float,
                              ) -> PlatformResult:
    cfg = STREAMING_PLATFORM_TARGETS[platform]
    target = float(cfg["target_lufs"])
    dbtp_target = float(cfg["target_dbtp"])
    delta = round(current_lufs - target, 2)

    is_compatible = (abs(delta) <= _PLATFORM_TOLERANCE_LU
                      and true_peak_dbtp <= dbtp_target + 0.1)
    # Normalization only happens when platform's normalization is on AND
    # there's a meaningful delta. SoundCloud doesn't normalize.
    will_normalize = (cfg["normalization"] != "none"
                       and abs(delta) > _PLATFORM_TOLERANCE_LU)
    # Spotify is the only platform that applies a limiter when masters
    # are over the target by a wide margin. We approximate: delta > 3 LU.
    will_lose_dynamics = bool(platform == "spotify" and delta > 3.0)

    rec = _platform_recommendation(
        platform, delta, will_normalize, will_lose_dynamics,
        dbtp_target, true_peak_dbtp,
    )
    return PlatformResult(
        platform=platform,
        is_compatible=is_compatible,
        target_lufs=target,
        current_lufs=current_lufs,
        delta_lu=delta,
        will_be_normalized=will_normalize,
        will_lose_dynamics=will_lose_dynamics,
        recommendation=rec,
    )


def analyze_streaming_compatibility(current_lufs: float,
                                       true_peak_dbtp: float,
                                       ) -> StreamingCompatibility:
    """Score the master against all 5 platforms."""
    spotify   = _build_platform_result("spotify",     current_lufs, true_peak_dbtp)
    apple     = _build_platform_result("apple_music", current_lufs, true_peak_dbtp)
    youtube   = _build_platform_result("youtube",     current_lufs, true_peak_dbtp)
    tidal     = _build_platform_result("tidal",       current_lufs, true_peak_dbtp)
    soundcloud= _build_platform_result("soundcloud",  current_lufs, true_peak_dbtp)

    # Best fit: platform whose target is closest to current_lufs
    candidates = [spotify, apple, youtube, tidal, soundcloud]
    best = min(candidates, key=lambda p: abs(p.delta_lu))

    # Roll up high-signal insights + suggestions
    insights: list[str] = []
    suggestions: list[str] = []

    # If any platform is currently compatible, call that out.
    compatible_platforms = [p for p in candidates if p.is_compatible]
    if compatible_platforms:
        names = ", ".join(p.platform.replace("_", " ").title()
                            for p in compatible_platforms)
        insights.append(f"Master is platform-compatible for: {names}.")
    else:
        insights.append(
            f"Master is outside the ±{_PLATFORM_TOLERANCE_LU:.1f} LU "
            f"window of all 5 platforms — best fit is "
            f"{best.platform.replace('_', ' ').title()} (delta {best.delta_lu:+.1f} LU)."
        )

    if true_peak_dbtp > -1.0:
        insights.append(
            f"True peak {true_peak_dbtp:.1f} dBTP exceeds the universal "
            f"-1 dBTP streaming ceiling. Engage true-peak limiting on the master."
        )
        suggestions.append(
            "Set the master limiter ceiling to -1 dBTP (most modern "
            "limiters expose this directly). FabFilter Pro-L 2, oxford "
            "Limiter v3 both have true-peak modes."
        )

    if spotify.will_lose_dynamics:
        insights.append(
            f"Spotify will engage its loudness limiter — your hot master "
            f"({spotify.current_lufs:.1f} LUFS, {spotify.delta_lu:+.1f} LU "
            f"vs Spotify) loses the transient design you carved at the "
            f"mix bus."
        )
        suggestions.append(
            "Pull the master back to -14 LUFS for Spotify-first delivery. "
            "Or accept the platform limiter and reference Spotify Connect "
            "to hear what it will sound like normalized."
        )

    return StreamingCompatibility(
        spotify_compatible=spotify,
        apple_music_compatible=apple,
        youtube_compatible=youtube,
        tidal_compatible=tidal,
        soundcloud_compatible=soundcloud,
        overall_best_fit=best.platform,
        insights=insights,
        suggestions=suggestions,
    )


__all__ = [
    "PlatformResult", "StreamingCompatibility",
    "analyze_streaming_compatibility",
]
