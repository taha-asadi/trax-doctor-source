"""Per-band stereo field analysis — Phase 2B.

The Phase 2A.3 stereo_analysis emits a whole-track width number. For
mixing feedback we need per-band detail: bass should narrow toward
mono for low-end power, while highs benefit from being wide.

Method: FFT-domain split of the stereo signal into low (<200 Hz),
mid (200-2000 Hz), and high (>2000 Hz) bands, then compute side/mid
energy ratio per band. Maps to a width score 0..1 per band.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

import numpy as np

from audio_analysis.audio_loader import AudioFile
from mixing.genre_mix_targets    import get_genre_mix_targets


# Band edges (Hz)
_BAND_LOW   = (0,    200)
_BAND_MID   = (200,  2000)
_BAND_HIGH  = (2000, 20000)


@dataclass
class StereoAnalysis:
    width_at_low:        float       # 0..1
    width_at_mid:        float       # 0..1
    width_at_high:       float       # 0..1
    is_bass_too_wide:    bool
    is_high_too_narrow:  bool
    mono_compatibility:  float       # 0..1
    side_to_mid_ratio:   float
    phase_correlation:   float
    insights:            list[str] = field(default_factory=list)
    suggestions:         list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "width_at_low":       self.width_at_low,
            "width_at_mid":       self.width_at_mid,
            "width_at_high":      self.width_at_high,
            "is_bass_too_wide":   self.is_bass_too_wide,
            "is_high_too_narrow": self.is_high_too_narrow,
            "mono_compatibility": self.mono_compatibility,
            "side_to_mid_ratio":  self.side_to_mid_ratio,
            "phase_correlation":  self.phase_correlation,
            "insights":           list(self.insights),
            "suggestions":        list(self.suggestions),
        }


def _band_filter(spectrum: np.ndarray, freqs: np.ndarray,
                   lo_hz: float, hi_hz: float) -> np.ndarray:
    mask = (freqs >= lo_hz) & (freqs < hi_hz)
    out = np.zeros_like(spectrum)
    out[mask] = spectrum[mask]
    return out


def _band_rms_time_domain(spectrum: np.ndarray, n_samples: int) -> float:
    """Inverse-FFT the band-limited spectrum and return its RMS."""
    td = np.fft.irfft(spectrum, n=n_samples)
    if td.size == 0:
        return 0.0
    return float(np.sqrt(np.mean(np.square(td))))


def _width_per_band(stereo: np.ndarray, sr: int) -> tuple[float, float, float]:
    """Returns (width_low, width_mid, width_high), each in 0..1.

    For each band, compute side-to-mid energy ratio. width = clamp(ratio / 1.5).
    """
    if stereo.ndim != 2 or stereo.shape[0] != 2:
        return 0.0, 0.0, 0.0
    L, R = stereo[0], stereo[1]
    mid  = 0.5 * (L + R)
    side = 0.5 * (L - R)

    n = mid.shape[0]
    if n < 64:
        return 0.0, 0.0, 0.0
    mid_spec  = np.fft.rfft(mid)
    side_spec = np.fft.rfft(side)
    freqs     = np.fft.rfftfreq(n, d=1.0 / sr)

    widths: list[float] = []
    for lo, hi in (_BAND_LOW, _BAND_MID, _BAND_HIGH):
        mid_band  = _band_filter(mid_spec,  freqs, lo, hi)
        side_band = _band_filter(side_spec, freqs, lo, hi)
        mid_rms   = _band_rms_time_domain(mid_band,  n)
        side_rms  = _band_rms_time_domain(side_band, n)
        ratio = side_rms / max(mid_rms, 1e-9)
        widths.append(float(min(1.0, ratio / 1.5)))
    return widths[0], widths[1], widths[2]


def analyze_stereo_field(audio: AudioFile,
                          loudness_stereo: Optional[dict],
                          genre: str) -> StereoAnalysis:
    """Build a StereoAnalysis from the AudioFile + the stereo dict from
    audio_analysis.StereoResult.to_dict(). When the source is mono, the
    per-band widths are 0 and the result still serializes cleanly."""
    if audio.stereo_samples is None or audio.stereo_samples.shape[0] < 2:
        return StereoAnalysis(
            width_at_low=0.0, width_at_mid=0.0, width_at_high=0.0,
            is_bass_too_wide=False, is_high_too_narrow=False,
            mono_compatibility=1.0,
            side_to_mid_ratio=0.0,
            phase_correlation=1.0,
            insights=["Source is mono — no stereo field to analyze."],
            suggestions=[],
        )

    w_low, w_mid, w_high = _width_per_band(audio.stereo_samples, audio.sample_rate)

    s2m = float((loudness_stereo or {}).get("side_to_mid_ratio", 0.0))
    corr = float((loudness_stereo or {}).get("phase_correlation", 1.0))
    mono_compat = float((loudness_stereo or {}).get("is_mono_compatible", True))
    # is_mono_compatible from StereoResult is bool; soft-map to a [0,1] score.
    mono_compat_score = 1.0 if mono_compat else 0.4

    # Heuristic thresholds (tuned for dance music).
    is_bass_too_wide   = w_low  > 0.30      # bass should largely be mono
    is_high_too_narrow = w_high < 0.30      # highs should have some width

    insights:    list[str] = []
    suggestions: list[str] = []

    if is_bass_too_wide:
        insights.append(
            f"Bass stereo width is {w_low:.2f} — wider than ideal. Stereo "
            f"low-end loses power on club systems and risks phase issues."
        )
        suggestions.append(
            "Apply a mono-maker plugin below 100-150 Hz on the bass bus, "
            "or use mid-side EQ to narrow side energy below the genre's "
            "bass-mono threshold."
        )
    if is_high_too_narrow:
        insights.append(
            f"High band stereo width is {w_high:.2f} — narrower than typical. "
            f"The mix may feel small or center-locked."
        )
        suggestions.append(
            "Widen highs with a stereo widener on the cymbal/hat bus, or "
            "use a Haas-effect delay on reverbs/atmospheres."
        )
    if corr < 0.3:
        insights.append(
            f"Phase correlation is {corr:.2f} — significant cancellation "
            f"risk if the mix is summed to mono."
        )
        suggestions.append(
            "Check side energy in lows. Mono-sum the master and listen for "
            "elements that vanish — those have phase issues."
        )

    # Genre-aware sanity on bass mono threshold
    targets = get_genre_mix_targets(genre) or {}
    bass_mono_hz = float(targets.get("bass_mono_threshold_hz", 120))
    if not insights:
        insights.append(
            f"Stereo field reads cleanly — low {w_low:.2f}, mid {w_mid:.2f}, "
            f"high {w_high:.2f}, correlation {corr:.2f}."
        )

    return StereoAnalysis(
        width_at_low=round(w_low,  3),
        width_at_mid=round(w_mid,  3),
        width_at_high=round(w_high, 3),
        is_bass_too_wide=is_bass_too_wide,
        is_high_too_narrow=is_high_too_narrow,
        mono_compatibility=round(mono_compat_score, 3),
        side_to_mid_ratio=round(s2m, 3),
        phase_correlation=round(corr, 3),
        insights=insights,
        suggestions=suggestions,
    )


__all__ = ["StereoAnalysis", "analyze_stereo_field"]
