"""Delivery requirements — Phase 2C.

Validates technical delivery requirements: sample rate, bit depth,
file format. These are the boring-but-critical checks distributors
will flag (or auto-reject) if the master isn't right.

Inputs come from audio_metadata in the API response, which carries
sample_rate, original_format, and is_stereo_source. Bit depth is
generally not exposed by librosa loaders — we surface it as unknown
when we can't determine it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


# Streaming-platform delivery minimums (as of 2026).
_MIN_SAMPLE_RATE   = 44100      # CD-quality minimum
_PREFERRED_SR      = 48000      # most platforms prefer 48 kHz for native delivery
_MIN_BIT_DEPTH     = 16          # 16-bit minimum
_PREFERRED_BIT_DEPTH = 24       # 24-bit preferred (mastering input + Tidal/Apple lossless)
_ACCEPTED_FORMATS  = {"wav", "flac"}    # the formats distributors accept


@dataclass
class DeliveryRequirements:
    sample_rate_ok:            bool
    sample_rate:               int
    bit_depth_ok:              Optional[bool]   # None when bit depth unknown
    bit_depth:                 Optional[int]
    file_format_appropriate:   bool
    file_format:               str
    embedded_metadata_present: bool             # ID3 / Vorbis comments etc.
    isrc_present:              bool             # heuristic — we don't usually have ISRC at this stage
    suggestions:               list[str] = field(default_factory=list)
    notes:                     list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "sample_rate_ok":            self.sample_rate_ok,
            "sample_rate":               self.sample_rate,
            "bit_depth_ok":              self.bit_depth_ok,
            "bit_depth":                 self.bit_depth,
            "file_format_appropriate":   self.file_format_appropriate,
            "file_format":               self.file_format,
            "embedded_metadata_present": self.embedded_metadata_present,
            "isrc_present":              self.isrc_present,
            "suggestions":               list(self.suggestions),
            "notes":                     list(self.notes),
        }


def analyze_delivery_requirements(audio_metadata: dict) -> DeliveryRequirements:
    """Build a DeliveryRequirements from the audio_metadata dict produced
    by AudioAnalyzer."""
    sr   = int(audio_metadata.get("sample_rate", 0))
    fmt  = str(audio_metadata.get("original_format", "")).lower()
    # bit_depth is not surfaced by librosa-style loaders; treat as unknown.
    # Future: soundfile.info() exposes subtype; we could plumb that through.
    bit_depth: Optional[int] = audio_metadata.get("bit_depth")

    sr_ok    = sr >= _MIN_SAMPLE_RATE
    fmt_ok   = fmt in _ACCEPTED_FORMATS
    if bit_depth is None:
        bit_depth_ok = None
    else:
        bit_depth_ok = bit_depth >= _MIN_BIT_DEPTH

    # Embedded metadata + ISRC checks are essentially "no" until we get a
    # distribution-side delivery pipeline. Surface honestly.
    embedded_metadata = False
    isrc_present      = False

    suggestions: list[str] = []
    notes:       list[str] = []

    if not sr_ok:
        suggestions.append(
            f"Sample rate is {sr} Hz — below the {_MIN_SAMPLE_RATE} Hz "
            f"minimum for streaming delivery. Re-bounce at 44.1 kHz or 48 kHz."
        )
    elif sr < _PREFERRED_SR:
        notes.append(
            f"Sample rate is {sr} Hz — acceptable for streaming, but "
            f"48 kHz is preferred for native delivery on most platforms."
        )

    if bit_depth_ok is False:
        suggestions.append(
            f"Bit depth is {bit_depth}-bit — below the 16-bit minimum. "
            f"Re-bounce at 24-bit if delivering for mastering / Tidal lossless / "
            f"Apple Lossless, or 16-bit minimum for standard streaming."
        )
    elif bit_depth_ok is None:
        notes.append(
            "Bit depth not detected from the upload. Verify the bounce is "
            "at least 16-bit (24-bit preferred for mastering input or "
            "lossless delivery)."
        )
    elif bit_depth is not None and bit_depth < _PREFERRED_BIT_DEPTH:
        notes.append(
            f"Bit depth is {bit_depth}-bit — acceptable, but 24-bit is "
            f"preferred for mastering input and lossless platforms."
        )

    if not fmt_ok:
        suggestions.append(
            f"File format is {fmt!r} — not an accepted delivery format. "
            f"Bounce to .wav or .flac for distributor / mastering input. "
            f"Don't deliver mp3 as a master — lossy compression bakes in "
            f"artifacts the mastering engineer can't undo."
        )

    if not embedded_metadata:
        notes.append(
            "Embedded metadata (track title, artist, ISRC) hasn't been "
            "verified. Tag your master before sending to distributor — "
            "missing metadata is the #1 cause of distributor rejection."
        )

    return DeliveryRequirements(
        sample_rate_ok=sr_ok,
        sample_rate=sr,
        bit_depth_ok=bit_depth_ok,
        bit_depth=bit_depth,
        file_format_appropriate=fmt_ok,
        file_format=fmt,
        embedded_metadata_present=embedded_metadata,
        isrc_present=isrc_present,
        suggestions=suggestions,
        notes=notes,
    )


__all__ = ["DeliveryRequirements", "analyze_delivery_requirements"]
