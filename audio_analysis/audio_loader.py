"""Audio loader — Phase 2A.3.

Loads .wav / .mp3 / .flac into a normalized in-memory representation that
the rest of the audio_analysis pipeline consumes. WAV + FLAC load natively
via soundfile; MP3 requires ffmpeg + audioread on the system. When MP3
backend is unavailable we surface a clean error instead of crashing.

Why we don't reuse the top-level audio_analyzer.py: that module computes
master/mixdown metrics on raw PCM bytes (LUFS, spectral bands, stereo
width). The Phase 2A.3 path needs additional MIR features (tempo, key,
structure, harmonic) that work on librosa-style mono float32 buffers at
a fixed sample rate. The new loader produces THAT representation, while
the legacy mastering-mode analyzer keeps its own loader for its own use.
"""

from __future__ import annotations

import io
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Union

import numpy as np


logger = logging.getLogger(__name__)


# librosa is imported lazily so the rest of the codebase doesn't pay the
# import cost (~300ms) unless audio analysis is actually used.
_librosa = None
_soundfile = None


def _ensure_libs() -> None:
    global _librosa, _soundfile
    if _librosa is None:
        import librosa as _lib
        _librosa = _lib
    if _soundfile is None:
        import soundfile as _sf
        _soundfile = _sf


# ── AudioFile dataclass ────────────────────────────────────────────────────

@dataclass
class AudioFile:
    samples:             np.ndarray             # mono float32, [-1.0, 1.0]
    sample_rate:         int                    # standardized (default 44100)
    duration_seconds:    float
    original_format:     str                    # 'wav' | 'mp3' | 'flac'
    bit_depth:           Optional[int]          # may be None when unknowable
    is_stereo_source:    bool                   # whether the source had >= 2 channels
    stereo_samples:      Optional[np.ndarray] = None   # shape (2, N) when source was stereo
    original_loudness_lufs: Optional[float] = None
    notes:               list[str]             = field(default_factory=list)

    @property
    def n_samples(self) -> int:
        return int(self.samples.shape[-1])


class AudioLoadError(ValueError):
    """Raised when a file can't be loaded for any reason."""


# ── Loader ─────────────────────────────────────────────────────────────────

_DEFAULT_SR             = 44100
_MIN_DURATION_SECONDS   = 1.0
_SOFT_MAX_DURATION_SEC  = 30 * 60        # 30 minutes — beyond is warned, not blocked


class AudioLoader:
    """Loads audio from a path or bytes into an AudioFile."""

    def __init__(self, target_sample_rate: int = _DEFAULT_SR):
        self.target_sr = int(target_sample_rate)

    # ── Public API ────────────────────────────────────────────────────

    def load_audio(self, source: Union[Path, str, bytes],
                    *, filename_hint: Optional[str] = None) -> AudioFile:
        """Load audio from a filesystem path or raw bytes. `filename_hint`
        is used only to pick the format when raw bytes are passed."""
        _ensure_libs()
        if isinstance(source, (str, Path)):
            return self._load_from_path(Path(source))
        if isinstance(source, bytes):
            if not filename_hint:
                raise AudioLoadError("loading from bytes requires filename_hint to determine format")
            return self._load_from_bytes(source, filename_hint)
        raise AudioLoadError(f"unsupported source type: {type(source).__name__}")

    # ── Format detection ──────────────────────────────────────────────

    @staticmethod
    def _format_from_name(name: str) -> str:
        n = name.lower()
        if n.endswith(".wav"):  return "wav"
        if n.endswith(".mp3"):  return "mp3"
        if n.endswith(".flac"): return "flac"
        if n.endswith(".m4a"):  return "m4a"
        if n.endswith(".ogg"):  return "ogg"
        return "unknown"

    # ── Internal load paths ───────────────────────────────────────────

    def _load_from_path(self, path: Path) -> AudioFile:
        if not path.exists():
            raise AudioLoadError(f"file not found: {path}")
        fmt = self._format_from_name(path.name)
        if fmt == "unknown":
            raise AudioLoadError(
                f"unsupported format for {path.name!r}. "
                f"Supported: .wav / .mp3 / .flac (also .m4a, .ogg if ffmpeg present)"
            )
        try:
            data, sr = self._read_with_librosa(str(path), fmt)
        except Exception as e:
            raise AudioLoadError(f"failed to read {path.name}: {e}")
        return self._build_audio_file(data, sr, fmt, source_label=path.name)

    def _load_from_bytes(self, content: bytes, filename: str) -> AudioFile:
        fmt = self._format_from_name(filename)
        if fmt == "unknown":
            raise AudioLoadError(f"unsupported format for filename {filename!r}")
        try:
            data, sr = self._read_with_librosa(io.BytesIO(content), fmt)
        except Exception as e:
            raise AudioLoadError(f"failed to read in-memory audio ({filename}): {e}")
        return self._build_audio_file(data, sr, fmt, source_label=filename)

    def _read_with_librosa(self, source, fmt: str):
        """librosa.load handles WAV/FLAC natively via soundfile, MP3 via
        audioread + ffmpeg. We force mono=False to keep the stereo channels
        accessible — we'll mono-sum into AudioFile.samples ourselves."""
        # mono=False returns shape (channels, N) or (N,) for mono sources.
        data, sr = _librosa.load(source, sr=self.target_sr, mono=False)
        if data.ndim == 1:
            # Already mono
            return data.astype(np.float32, copy=False), int(sr)
        # Stereo (or multi-channel) — take the first 2 channels.
        if data.shape[0] > 2:
            data = data[:2, :]
        return data.astype(np.float32, copy=False), int(sr)

    # ── Post-load shaping ─────────────────────────────────────────────

    def _build_audio_file(self, data: np.ndarray, sr: int, fmt: str,
                            *, source_label: str) -> AudioFile:
        notes: list[str] = []
        if data.ndim == 2:
            stereo_samples = data
            mono = np.mean(data, axis=0).astype(np.float32, copy=False)
            is_stereo_source = data.shape[0] >= 2
        else:
            stereo_samples = None
            mono = data
            is_stereo_source = False

        duration = float(mono.shape[-1] / sr) if sr > 0 else 0.0
        if duration < _MIN_DURATION_SECONDS:
            raise AudioLoadError(
                f"audio is too short ({duration:.2f}s). "
                f"Minimum supported length is {_MIN_DURATION_SECONDS}s."
            )
        if duration > _SOFT_MAX_DURATION_SEC:
            notes.append(
                f"audio is unusually long ({duration / 60:.1f} minutes). "
                f"Some analyses may be slow."
            )

        # NaN / inf guard — defensive; corrupt files occasionally produce these.
        if not np.all(np.isfinite(mono)):
            notes.append("non-finite samples present; clamped to zero.")
            mono = np.nan_to_num(mono, nan=0.0, posinf=0.0, neginf=0.0)

        return AudioFile(
            samples=mono,
            sample_rate=sr,
            duration_seconds=duration,
            original_format=fmt,
            bit_depth=None,
            is_stereo_source=is_stereo_source,
            stereo_samples=stereo_samples,
            notes=notes,
        )


__all__ = ["AudioFile", "AudioLoader", "AudioLoadError"]
