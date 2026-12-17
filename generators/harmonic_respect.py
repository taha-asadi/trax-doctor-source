"""Harmonic respect — chord tone preference and chromaticism levels.

When a chord_progression is supplied to MelodyGenerator, this module helps
pick pitches that:
  - prefer chord tones on strong beats
  - allow passing/neighbor tones on weak beats
  - respect the genre's chromaticism level (how often non-scale tones are OK)

genre_chromaticism_level returns a 0.0–1.0 float:
  0.0 → strictly diatonic (only scale tones)
  0.5 → moderate chromaticism (passing tones welcome)
  1.0 → heavy chromaticism (jazz-style)
"""

from __future__ import annotations

import logging
from typing import Optional

from generators.chord_parser           import PITCH_CLASS, parse_chord, ChordSpec
from generators.voicing_strategies     import chord_intervals


logger = logging.getLogger(__name__)


# ── Chord-tone extraction ───────────────────────────────────────────────────

def chord_tones_pc(chord_spec_or_str) -> set[int]:
    """Return the pitch-class set (0-11) of all tones in the chord.

    Accepts either a ChordSpec or a string notation (parses on the fly).
    """
    if isinstance(chord_spec_or_str, str):
        spec = parse_chord(chord_spec_or_str)
    else:
        spec = chord_spec_or_str
    root_pc = PITCH_CLASS.get(spec.root, 0)
    intervals = chord_intervals(spec)
    return {(root_pc + i) % 12 for i in intervals}


def is_chord_tone(pitch: int, chord_pcs: set[int]) -> bool:
    return (pitch % 12) in chord_pcs


# ── Strong-beat detection (re-exported convenience) ────────────────────────

def is_strong_beat(beat_offset: float, beats_per_bar: int = 4) -> bool:
    """Beats 1 and 3 of every bar are strong (4/4 assumed)."""
    pos_in_bar = beat_offset % beats_per_bar
    return any(abs(pos_in_bar - t) < 0.125 for t in (0.0, 2.0))


# ── Genre chromaticism levels ──────────────────────────────────────────────

_GENRE_CHROMATICISM: dict[str, float] = {
    "trance":                0.05,
    "progressive_trance":    0.08,
    "techno":                0.05,
    "peak_time_techno":      0.05,
    "driving_techno":        0.10,
    "melodic_techno":        0.15,
    "tech_house":            0.10,
    "deep_house":            0.20,
    "disco_house":           0.25,
    "big_room_edm":          0.05,
    "future_rave_mainstage": 0.10,
    "edm_general":           0.15,
    "synthwave":             0.05,
    "future_bass":           0.25,
    "dance_pop":             0.10,
    "lo-fi_hip_hop":         0.40,    # jazz-influenced
    "ambient":               0.15,
    "eurodance":             0.10,
    "reggaeton":             0.20,
}


def genre_chromaticism_level(genre: str) -> float:
    """0.0 = strictly diatonic. 1.0 = heavy chromaticism. Default 0.10."""
    return _GENRE_CHROMATICISM.get(genre, 0.10)


# ── Pitch selection helper ─────────────────────────────────────────────────

def select_pitch_for_beat(
    *,
    candidate_pitch:   int,
    scale_pcs:         set[int],
    chord_pcs:         Optional[set[int]] = None,
    is_strong:         bool = False,
    previous_pitch:    Optional[int] = None,
    chromaticism:      float = 0.10,
) -> int:
    """Snap a candidate pitch to a musically appropriate alternative.

    Rules (in priority order):
      1. Strong beat + chord present → prefer a chord tone within ±2 semitones
      2. Otherwise → prefer scale tones within ±1 semitone
      3. Non-scale tones allowed at probability `chromaticism` when on weak beats

    `previous_pitch` is currently informational (future smoothness work).
    """
    pc = candidate_pitch % 12

    # Already a chord tone on strong beat — perfect
    if is_strong and chord_pcs and pc in chord_pcs:
        return candidate_pitch
    # Already a scale tone — fine for weak beats
    if pc in scale_pcs:
        # Light random allowance for chromaticism — but we keep determinism,
        # so chromaticism is a documented preference, not a stochastic effect.
        return candidate_pitch

    # Non-scale, non-chord tone. Snap to nearest scale tone within ±2.
    for offset in (1, -1, 2, -2):
        adj = candidate_pitch + offset
        if (adj % 12) in scale_pcs:
            # If chord context and strong beat, prefer chord tone
            if is_strong and chord_pcs and (adj % 12) in chord_pcs:
                return adj
            # Allow chromatic passing tone proportional to chromaticism
            if not is_strong and chromaticism > 0.3:
                # High-chromaticism genres get the original non-scale tone
                return candidate_pitch
            return adj

    # No scale tone found within ±2 — return original
    return candidate_pitch


# ── Scale intervals (semitones from tonic) ────────────────────────────────

SCALE_INTERVALS_BY_MODE: dict[str, list[int]] = {
    "major":   [0, 2, 4, 5, 7, 9, 11],
    "minor":   [0, 2, 3, 5, 7, 8, 10],
    "dorian":  [0, 2, 3, 5, 7, 9, 10],
    "phrygian":[0, 1, 3, 5, 7, 8, 10],
    "mixolydian":[0, 2, 4, 5, 7, 9, 10],
}


def scale_pcs(root: str, mode: str = "minor") -> set[int]:
    """Return the pitch-class set for the scale starting at `root`."""
    root_pc = PITCH_CLASS.get(root, 0)
    intervals = SCALE_INTERVALS_BY_MODE.get(mode, SCALE_INTERVALS_BY_MODE["minor"])
    return {(root_pc + i) % 12 for i in intervals}


def parse_key_string(key_str: str) -> tuple[str, str, list[int]]:
    """Parse 'G minor' / 'C major' → (root, mode, scale_intervals).
    Default mode is 'minor' if not specified (most TRAX genres)."""
    import re
    m = re.match(
        r"^(?P<r>[A-G][#b]?)\s*(?P<mode>minor|major|min|maj|m)?$",
        (key_str or "").strip(), re.IGNORECASE,
    )
    if not m:
        return "C", "minor", SCALE_INTERVALS_BY_MODE["minor"]
    root = m.group("r")
    mode_raw = (m.group("mode") or "minor").lower()
    if mode_raw in ("min", "m"):
        mode = "minor"
    elif mode_raw == "maj":
        mode = "major"
    else:
        mode = mode_raw
    return root, mode, SCALE_INTERVALS_BY_MODE.get(mode, SCALE_INTERVALS_BY_MODE["minor"])
