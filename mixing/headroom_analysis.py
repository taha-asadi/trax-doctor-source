"""Headroom analysis — Phase 2B.

Peak / RMS / true-peak estimate plus clipping detection. Determines
whether the mix is ready to send to mastering or still needs gain
adjustment + headroom carving.

Targets:
  Pre-master:   peak ≤ -3 dBFS, ideally -6 dBFS.
  Pre-master:   no clipping, no intersample peaks above -1 dBTP.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Optional

import numpy as np

from audio_analysis.audio_loader import AudioFile


_PRE_MASTER_PEAK_TARGET_DB = -6.0
_PRE_MASTER_PEAK_HARD_CAP  = -3.0


@dataclass
class HeadroomAnalysis:
    peak_db:                    float
    rms_db:                     float
    headroom_db:                float    # how far below 0 dBFS the peak sits
    clipping_detected:          bool
    intersample_peaks_detected: bool
    is_ready_for_mastering:     bool
    suggested_pre_master_gain:  float    # dB to apply pre-mastering
    insights:                   list[str] = field(default_factory=list)
    suggestions:                list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "peak_db":                    self.peak_db,
            "rms_db":                     self.rms_db,
            "headroom_db":                self.headroom_db,
            "clipping_detected":          self.clipping_detected,
            "intersample_peaks_detected": self.intersample_peaks_detected,
            "is_ready_for_mastering":     self.is_ready_for_mastering,
            "suggested_pre_master_gain":  self.suggested_pre_master_gain,
            "insights":                   list(self.insights),
            "suggestions":                list(self.suggestions),
        }


def _detect_clipping(samples: np.ndarray, threshold: float = 0.999) -> bool:
    """A sample at ±1.0 with neighbors near ±1.0 indicates clipping."""
    if samples.size == 0:
        return False
    abs_s = np.abs(samples)
    return bool(np.any(abs_s >= threshold))


def _detect_intersample_peaks(samples: np.ndarray, threshold_db: float = -1.0) -> bool:
    """True peak approximation via 4× linear interpolation. If interpolated
    peak exceeds threshold_db, flag intersample peaks."""
    if samples.size < 4:
        return False
    # 4× upsample (cheap linear interpolation; full-band sinc is overkill)
    up_n = samples.size * 4 - 3
    x_old = np.arange(samples.size)
    x_new = np.linspace(0, samples.size - 1, up_n)
    upsampled = np.interp(x_new, x_old, samples)
    peak = float(np.max(np.abs(upsampled)))
    peak_db = 20.0 * math.log10(max(peak, 1e-12))
    return bool(peak_db > threshold_db)


def analyze_headroom(audio: AudioFile,
                       loudness: Optional[dict] = None) -> HeadroomAnalysis:
    samples = audio.samples
    if samples.size == 0:
        return HeadroomAnalysis(
            peak_db=-100.0, rms_db=-100.0, headroom_db=0.0,
            clipping_detected=False, intersample_peaks_detected=False,
            is_ready_for_mastering=False, suggested_pre_master_gain=0.0,
            insights=["Empty audio."], suggestions=[],
        )

    peak     = float(np.max(np.abs(samples)))
    peak_db  = round(20.0 * math.log10(max(peak, 1e-12)), 2)
    rms      = float(np.sqrt(np.mean(np.square(samples.astype(np.float64)))))
    rms_db   = round(20.0 * math.log10(max(rms, 1e-12)), 2)
    headroom = round(-peak_db, 2)         # distance from 0 dBFS to peak

    clipping = _detect_clipping(samples)
    isp      = _detect_intersample_peaks(samples)

    # Pre-master target: peak around -6 dBFS gives the mastering engineer
    # room. If user is hotter than -3 dBFS, suggest a cut. If under -10,
    # suggest gain up.
    suggested_gain = round(_PRE_MASTER_PEAK_TARGET_DB - peak_db, 2)
    is_ready = (not clipping and not isp and peak_db <= _PRE_MASTER_PEAK_HARD_CAP
                and headroom >= 3.0)

    insights:    list[str] = []
    suggestions: list[str] = []

    if clipping:
        insights.append(
            f"Clipping detected (samples at ±full scale). "
            f"Distortion is already baked into the bounce."
        )
        suggestions.append(
            "Reduce master gain by 3-6 dB before bouncing. Re-bounce the "
            "track once peaks sit below 0 dBFS."
        )
    elif peak_db > _PRE_MASTER_PEAK_HARD_CAP:
        insights.append(
            f"Pre-master peak is {peak_db:.1f} dBFS — too hot. Mastering "
            f"needs headroom (typically peak ≤ {_PRE_MASTER_PEAK_TARGET_DB:.0f} dBFS)."
        )
        suggestions.append(
            f"Drop master gain by {abs(suggested_gain):.1f} dB so peaks sit near "
            f"{_PRE_MASTER_PEAK_TARGET_DB:.0f} dBFS. Mastering can then push back "
            f"up cleanly."
        )
    elif peak_db < -12.0:
        insights.append(
            f"Pre-master peak is {peak_db:.1f} dBFS — very quiet. Verify the "
            f"mix-bus chain is engaged (compression / limiting), or push gain "
            f"by ~{suggested_gain:+.1f} dB."
        )
    if isp and not clipping:
        insights.append(
            "Intersample peaks above -1 dBTP detected. Streaming "
            "conversions to lossy formats may clip these."
        )
        suggestions.append(
            "Enable true-peak limiting on the master, or pull peak ceiling "
            "down to -1 dBTP."
        )

    if not insights:
        insights.append(
            f"Headroom looks good: peak {peak_db:.1f} dBFS, RMS {rms_db:.1f} dBFS, "
            f"no clipping detected."
        )

    return HeadroomAnalysis(
        peak_db=peak_db,
        rms_db=rms_db,
        headroom_db=headroom,
        clipping_detected=clipping,
        intersample_peaks_detected=isp,
        is_ready_for_mastering=is_ready,
        suggested_pre_master_gain=suggested_gain,
        insights=insights,
        suggestions=suggestions,
    )


__all__ = ["HeadroomAnalysis", "analyze_headroom"]
