"""Synthetic audio generators for Phase 2A.3 tests.

We don't commit binary audio fixtures to the repo. Instead, tests
generate deterministic WAVs in temp files at the values they need:
known BPM, known key, known structure shape, etc. Generators below
keep that logic in one place.
"""

from __future__ import annotations

import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, Optional

import numpy as np
import soundfile as sf


def synth_minor_triad(root_hz: float, sample_rate: int, duration: float,
                       amplitude: float = 0.06) -> np.ndarray:
    """Sustained A-minor triad (root + minor third + fifth) at root_hz.
    Returns mono float32 buffer."""
    t = np.linspace(0, duration, int(sample_rate * duration), endpoint=False)
    third  = root_hz * (6.0 / 5.0)     # minor third ratio
    fifth  = root_hz * 1.5             # perfect fifth
    sig = (np.sin(2 * np.pi * root_hz * t)
            + np.sin(2 * np.pi * third * t)
            + np.sin(2 * np.pi * fifth * t)) * amplitude
    return sig.astype(np.float32)


def synth_click_track(bpm: float, sample_rate: int, duration: float,
                       amplitude: float = 0.5) -> np.ndarray:
    """4-on-the-floor click track at the given BPM."""
    beat_period = 60.0 / bpm
    n_samples   = int(sample_rate * duration)
    out = np.zeros(n_samples, dtype=np.float32)
    width = max(1, int(0.005 * sample_rate))
    for bt in np.arange(0, duration, beat_period):
        idx = int(bt * sample_rate)
        if idx + width < n_samples:
            out[idx:idx + width] = amplitude
    return out


def synth_structure_envelope(sample_rate: int, duration: float,
                                loud_start: float = 5.0,
                                loud_end:   float = 10.0,
                                quiet_amp: float = 0.2,
                                loud_amp:  float = 1.0,
                                ) -> np.ndarray:
    """Envelope: quiet → loud → quiet, useful for structure detection tests."""
    t = np.linspace(0, duration, int(sample_rate * duration), endpoint=False)
    env = np.full_like(t, quiet_amp, dtype=np.float32)
    env[(t >= loud_start) & (t < loud_end)] = loud_amp
    return env


@contextmanager
def write_temp_wav(samples: np.ndarray, sample_rate: int) -> Iterator[Path]:
    """Context-managed WAV write to tempfile. samples may be 1-D (mono)
    or 2-D (N, channels)."""
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
        sf.write(f.name, samples, sample_rate)
        path = Path(f.name)
    try:
        yield path
    finally:
        try:
            path.unlink()
        except OSError:
            pass


def make_test_track(*, bpm: float = 130.0, root_hz: float = 440.0,
                     sample_rate: int = 44100, duration: float = 15.0,
                     stereo: bool = True,
                     ) -> np.ndarray:
    """Compose the canonical Phase 2A.3 test track: A-minor triad +
    click track + structure envelope. Returns mono (1D) or stereo (N×2)."""
    chord  = synth_minor_triad(root_hz, sample_rate, duration)
    clicks = synth_click_track(bpm, sample_rate, duration, amplitude=0.4)
    env    = synth_structure_envelope(sample_rate, duration)
    mono = (chord + clicks * 0.4) * env
    mono = mono.astype(np.float32)
    if not stereo:
        return mono
    right = np.roll(mono, 5)
    return np.stack([mono, right], axis=1)
