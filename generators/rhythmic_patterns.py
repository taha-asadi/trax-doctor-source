"""Genre-aware rhythmic patterns for chord generation.

v1 default: sustained 4-bar chord (one hit, full duration). A few genres
override with specific patterns:
  - tech_house / driving_techno / peak_time_techno / techno: offbeat stabs
    on the "&" of every quarter (the classic house/techno chord stab feel)
  - big_room_edm / future_rave_mainstage: sustained sidechain-pumped feel
    (we can't model sidechain compression in MIDI itself; we emit sustained
    chords and let the producer apply their own sidechain plugin)
  - dance_pop / disco_house: rhythmic on-beat stabs

Returns a list of (beat_offset, duration_beats, velocity) triples — one
chord per entry. The reharmonizer expands each triple into NoteEvent
entries (one per pitch).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class RhythmicEvent:
    """One rhythmic 'hit' of the chord."""
    beat_offset:    float    # absolute beat from the start of the pattern
    duration_beats: float
    velocity:       int      # 0–127


# How many bars the pattern spans (4 by default — Phase 2A.1 default).
_PATTERN_BARS = 4

# Genres where the chord is played as offbeat 16th-note stabs
_STAB_GENRES = {
    "tech_house", "driving_techno", "peak_time_techno", "techno",
    "disco_house", "eurodance",
}

# Genres where on-beat rhythmic stabs feel right (1, 2, 3, 4 of every bar)
_ON_BEAT_STAB_GENRES = {"dance_pop"}


def genre_rhythm_for_chord(genre: str, bpm: float, ts_num: int = 4,
                            bars: int = _PATTERN_BARS) -> list[RhythmicEvent]:
    """Return a rhythmic event list for one chord in the given genre.

    `bpm` is unused in the rhythm layout (rhythm is measured in beats, not
    seconds) but kept on the signature so future overrides can use it
    (e.g. swing percentage tied to tempo).
    """
    beats_per_bar = ts_num
    total_beats   = bars * beats_per_bar

    if genre in _STAB_GENRES:
        # Offbeat 16th-note stabs on every "&" of every beat
        events: list[RhythmicEvent] = []
        for bar in range(bars):
            for beat in range(beats_per_bar):
                start = bar * beats_per_bar + beat + 0.5
                events.append(RhythmicEvent(start, 0.25, 92))
        return events

    if genre in _ON_BEAT_STAB_GENRES:
        # On-beat stabs (1, 2, 3, 4 of each bar)
        events = []
        for bar in range(bars):
            for beat in range(beats_per_bar):
                events.append(RhythmicEvent(bar * beats_per_bar + beat, 0.5, 100))
        return events

    # Default: one sustained chord across the full pattern length
    return [RhythmicEvent(0.0, float(total_beats), 100)]
