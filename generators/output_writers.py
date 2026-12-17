"""Output writers for generator results.

write_midi is the only active implementation in Phase 2A.1. write_audio,
write_preset, and write_ableton raise NotImplementedYetError with a clear
message pointing at TRAX Remix.

write_midi uses mido to produce a Standard MIDI File Type 1 with:
  - tempo meta-message at tick 0 (from BPM)
  - key signature meta-message at tick 0 (when key parses cleanly)
  - a single track holding all NoteEvents
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Sequence

import mido

from generators.output_modes import NotImplementedYetError, OutputMode


logger = logging.getLogger(__name__)


# Standard tick resolution for our generated files. 480 ticks per quarter
# note is the most common DAW default and matches what Ableton exports.
TICKS_PER_BEAT = 480


@dataclass
class NoteEvent:
    """One MIDI note in tick-resolved time. The MIDI writer expects events
    sorted by start_tick; mido's MidiTrack uses delta-time so we sort
    internally before computing deltas."""
    pitch:           int    # 0–127
    start_tick:      int    # absolute tick from file start
    duration_ticks:  int
    velocity:        int    # 0–127

    def __post_init__(self) -> None:
        if not (0 <= self.pitch <= 127):
            raise ValueError(f"pitch={self.pitch} outside [0, 127]")
        if self.start_tick < 0:
            raise ValueError(f"start_tick={self.start_tick} cannot be negative")
        if self.duration_ticks < 1:
            raise ValueError(f"duration_ticks={self.duration_ticks} must be >= 1")
        if not (0 <= self.velocity <= 127):
            raise ValueError(f"velocity={self.velocity} outside [0, 127]")


# Mido accepts these key strings for its key_signature meta-message.
# Map our internal "G minor" / "C major" form to mido's "Gm" / "C".
_MIDO_KEY_RE = re.compile(
    r"^(?P<letter>[A-G])(?P<accidental>[#b]?)\s*"
    r"(?P<mode>minor|major|min|maj|m)?$",
    re.IGNORECASE,
)


def _to_mido_key(key_str: str) -> Optional[str]:
    """Convert 'G minor' → 'Gm', 'C major' → 'C', 'F#m' → 'F#m'. Returns
    None if the key string can't be parsed (writer omits the meta message)."""
    m = _MIDO_KEY_RE.match((key_str or "").strip())
    if not m:
        return None
    letter = m.group("letter").upper()
    accidental = m.group("accidental") or ""
    mode_raw = (m.group("mode") or "").lower()
    is_minor = mode_raw in ("minor", "min", "m")
    return f"{letter}{accidental}{'m' if is_minor else ''}"


def write_midi(
    notes: Sequence[NoteEvent],
    *,
    key: str,
    bpm: float,
    output_path: Path,
    track_name: str = "TRAX generated",
) -> Path:
    """Write a Standard MIDI File from a sequence of NoteEvents.

    Returns the resolved absolute path the file was written to.
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if bpm <= 0:
        raise ValueError(f"bpm must be positive, got {bpm}")

    midi = mido.MidiFile(ticks_per_beat=TICKS_PER_BEAT)
    track = mido.MidiTrack()
    midi.tracks.append(track)

    # Meta: track name, tempo, key signature
    track.append(mido.MetaMessage("track_name", name=track_name, time=0))
    track.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(bpm), time=0))
    mido_key = _to_mido_key(key)
    if mido_key:
        try:
            track.append(mido.MetaMessage("key_signature", key=mido_key, time=0))
        except (KeyError, ValueError) as exc:
            logger.warning("Could not write key_signature meta for %r: %s", key, exc)

    # Build (abs_tick, priority, msg) list. Priority: note_off before note_on
    # when both land on the same tick (avoids same-pitch retrigger artifacts).
    events: list[tuple[int, int, mido.Message]] = []
    for n in notes:
        on  = mido.Message("note_on",  note=n.pitch, velocity=n.velocity, time=0)
        off = mido.Message("note_off", note=n.pitch, velocity=0,          time=0)
        events.append((n.start_tick,                       1, on))
        events.append((n.start_tick + n.duration_ticks,    0, off))
    events.sort(key=lambda e: (e[0], e[1]))

    prev_tick = 0
    for abs_tick, _, msg in events:
        msg.time = abs_tick - prev_tick
        track.append(msg)
        prev_tick = abs_tick

    # End-of-track meta — mido adds one automatically on save, but emit
    # explicitly so the timing is predictable for our smoke tests.
    track.append(mido.MetaMessage("end_of_track", time=0))

    midi.save(str(output_path))
    return output_path.resolve()


def write_audio(*args, **kwargs) -> Path:
    """Audio rendering (MIDI + Nitonia samples). Phase 2A.1: not implemented."""
    raise NotImplementedYetError(OutputMode.AUDIO)


def write_preset(*args, **kwargs) -> Path:
    """Nitonia preset retrieval (.fxp copy to output). Phase 2A.1: not implemented."""
    raise NotImplementedYetError(OutputMode.PRESET)


def write_ableton(*args, **kwargs) -> Path:
    """Ableton template assembly (.als file). Phase 2A.1: not implemented."""
    raise NotImplementedYetError(OutputMode.ABLETON)
