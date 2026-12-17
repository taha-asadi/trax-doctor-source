"""Stereo analysis — Phase 2A.3.

Width, mid/side ratio, mono compatibility, and phase correlation.
Returns None for mono sources — caller should skip the stereo section.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import numpy as np

from audio_analysis.audio_loader import AudioFile


@dataclass
class StereoResult:
    width:                float
    side_to_mid_ratio:    float
    phase_correlation:    float
    is_mono_compatible:   bool
    is_phase_issue:       bool

    def to_dict(self) -> dict:
        return self.__dict__.copy()


def _rms(x: np.ndarray) -> float:
    return float(np.sqrt(np.mean(np.square(x.astype(np.float64))))) if x.size else 0.0


def analyze_stereo(audio: AudioFile) -> Optional[StereoResult]:
    """Returns None for mono sources."""
    if audio.stereo_samples is None or audio.stereo_samples.shape[0] < 2:
        return None
    left, right = audio.stereo_samples[0], audio.stereo_samples[1]

    mid = 0.5 * (left + right)
    side = 0.5 * (left - right)
    mid_rms = _rms(mid)
    side_rms = _rms(side)

    # Stereo width as the side-to-mid energy ratio, mapped to 0..1.
    # ratio in [0, ~2]; we squash with a soft cap.
    ratio = side_rms / max(mid_rms, 1e-9)
    width = float(min(1.0, ratio / 1.5))

    # Phase correlation: Pearson correlation between L and R.
    if left.std() > 0 and right.std() > 0:
        corr = float(np.corrcoef(left, right)[0, 1])
    else:
        corr = 1.0

    # Mono compatibility: the mid signal should retain most of the original
    # energy after summing. Side-heavy mixes lose content in mono.
    is_mono_compatible = ratio < 0.7

    # Phase issue: correlation below 0 means a sizeable portion of the
    # content cancels out in mono. Anything below ~0.3 deserves a warning.
    is_phase_issue = corr < 0.3

    return StereoResult(
        width=round(width, 3),
        side_to_mid_ratio=round(ratio, 3),
        phase_correlation=round(corr, 3),
        is_mono_compatible=is_mono_compatible,
        is_phase_issue=is_phase_issue,
    )


__all__ = ["StereoResult", "analyze_stereo"]
