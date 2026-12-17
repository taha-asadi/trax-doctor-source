"""Output modes for TRAX generators.

Phase 2A.1 supports MIDI only. The other three modes (AUDIO, PRESET, ABLETON)
exist as enum values so downstream code (frontend, API, generator subclasses)
can be written against the full interface today — TRAX Remix swaps in real
implementations later without changing call sites.

When a caller requests an unsupported mode in Phase 2A.1, the output writer
raises NotImplementedYetError with a clear message pointing at Remix.
"""

from __future__ import annotations

from enum import Enum


class OutputMode(str, Enum):
    """The kinds of generator output. (str-mixin makes JSON-serialization free.)"""
    MIDI    = "midi"      # Active in Phase 2A.1 — produces a .mid file via mido
    AUDIO   = "audio"     # TRAX Remix — renders audio by combining MIDI + Nitonia samples
    PRESET  = "preset"    # TRAX Remix — copies a matching Nitonia .fxp Serum preset
    ABLETON = "ableton"   # TRAX Remix — assembles a small .als template with the suggestion


# Modes that Phase 2A.1 honors. All other OutputMode values raise
# NotImplementedYetError when passed to the output writers.
SUPPORTED_OUTPUT_MODES: set[OutputMode] = {OutputMode.MIDI}


class NotImplementedYetError(NotImplementedError):
    """Raised when a caller requests an OutputMode that Phase 2A.1 doesn't
    implement yet. The message names the mode and points at TRAX Remix.

    This is a subclass of the standard NotImplementedError so callers using
    `except NotImplementedError:` still catch it, but the dedicated class
    makes our intent clear and lets the API layer return a specific HTTP
    response (e.g. 501 with a friendly explanation)."""

    def __init__(self, mode: OutputMode | str):
        mode_name = mode.value if isinstance(mode, OutputMode) else str(mode)
        super().__init__(
            f"Output mode {mode_name!r} will be implemented in TRAX Remix. "
            f"Phase 2A.1 supports MIDI only."
        )
        self.mode = mode_name
