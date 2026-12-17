"""Genre-specific bass rules — Phase 2A.1.3.

Each genre's rule dict picks three patterns from PATTERN_LIBRARY (primary /
alternative / variation = v1 / v2 / v3) and specifies the octave range,
velocity dynamics, and stylistic constraints.

Rule fields:
  primary_pattern:     str — name of the v1 pattern (genre-canonical)
  alternative_pattern: str — name of the v2 pattern (different style, same genre vocabulary)
  variation_pattern:   str — name of the v3 pattern (busier, more complex)
  octave_range:        tuple[int, int] — MIDI pitch bounds (low, high)
  velocity_dynamics:   dict[str, int] — maps velocity_class to MIDI 0-127
  duration_style:      str — "staccato" | "sustained" | "blended"
  octave_jump_frequency: str — "none" | "occasional" | "frequent"

A defaults dict at the bottom backstops missing fields so the generator
never sees a None value.
"""

from __future__ import annotations


_DEFAULT_RULES: dict = {
    "primary_pattern":       "offbeat_8ths",
    "alternative_pattern":   "syncopated_offbeat",
    "variation_pattern":     "rolling_16ths",
    "octave_range":          (28, 43),     # E1–G2
    "velocity_dynamics":     {"downbeat": 110, "offbeat": 95, "ghost": 70, "peak": 120},
    "duration_style":        "staccato",
    "octave_jump_frequency": "none",
}


GENRE_BASS_RULES: dict[str, dict] = {
    # ── Trance family — rolling/offbeat patterns, narrow octave range ──
    "trance": {
        "primary_pattern":       "offbeat_16ths",
        "alternative_pattern":   "offbeat_8ths",
        "variation_pattern":     "rolling_16ths_octave",
        "octave_range":          (36, 48),       # C2–C3
        "velocity_dynamics":     {"downbeat": 100, "offbeat": 95, "ghost": 70, "peak": 110},
        "duration_style":        "staccato",
        "octave_jump_frequency": "occasional",
    },
    "progressive_trance": {
        "primary_pattern":       "offbeat_16ths",
        "alternative_pattern":   "offbeat_8ths",
        "variation_pattern":     "rolling_16ths_octave",
        "octave_range":          (36, 48),
        "velocity_dynamics":     {"downbeat": 100, "offbeat": 95, "ghost": 70, "peak": 110},
        "duration_style":        "staccato",
        "octave_jump_frequency": "occasional",
    },

    # ── Techno family — varies from sparse to rolling ──
    "techno": {
        "primary_pattern":       "offbeat_8ths",
        "alternative_pattern":   "downbeat_quarters",
        "variation_pattern":     "rolling_16ths",
        "octave_range":          (28, 40),       # E1–E2
        "velocity_dynamics":     {"downbeat": 110, "offbeat": 90, "ghost": 65, "peak": 115},
        "duration_style":        "staccato",
        "octave_jump_frequency": "none",
    },
    "peak_time_techno": {
        "primary_pattern":       "rolling_16ths",
        "alternative_pattern":   "offbeat_16ths",
        "variation_pattern":     "rolling_16ths_octave",
        "octave_range":          (28, 40),
        "velocity_dynamics":     {"downbeat": 115, "offbeat": 100, "ghost": 75, "peak": 120},
        "duration_style":        "staccato",
        "octave_jump_frequency": "occasional",
    },
    "driving_techno": {
        "primary_pattern":       "syncopated_offbeat",
        "alternative_pattern":   "offbeat_8ths",
        "variation_pattern":     "rolling_16ths",
        "octave_range":          (28, 40),
        "velocity_dynamics":     {"downbeat": 110, "offbeat": 95, "ghost": 70, "peak": 115},
        "duration_style":        "staccato",
        "octave_jump_frequency": "none",
    },
    "melodic_techno": {
        "primary_pattern":       "offbeat_16ths",
        "alternative_pattern":   "syncopated_offbeat",
        "variation_pattern":     "rolling_16ths_octave",
        "octave_range":          (32, 44),       # G#1–G#2
        "velocity_dynamics":     {"downbeat": 105, "offbeat": 95, "ghost": 70, "peak": 110},
        "duration_style":        "blended",
        "octave_jump_frequency": "occasional",
    },

    # ── House family ──
    "tech_house": {
        "primary_pattern":       "offbeat_8ths",
        "alternative_pattern":   "dotted_18",
        "variation_pattern":     "offbeat_8ths_flourish",
        "octave_range":          (28, 43),
        "velocity_dynamics":     {"downbeat": 110, "offbeat": 90, "ghost": 70, "peak": 115},
        "duration_style":        "staccato",
        "octave_jump_frequency": "occasional",
    },
    "deep_house": {
        "primary_pattern":       "dotted_18",
        "alternative_pattern":   "offbeat_8ths",
        "variation_pattern":     "walking_bassline",
        "octave_range":          (32, 44),
        "velocity_dynamics":     {"downbeat": 100, "offbeat": 90, "ghost": 70, "peak": 105},
        "duration_style":        "blended",
        "octave_jump_frequency": "occasional",
    },
    "disco_house": {
        "primary_pattern":       "walking_bassline",
        "alternative_pattern":   "walking_8ths",
        "variation_pattern":     "dotted_18",
        "octave_range":          (32, 45),
        "velocity_dynamics":     {"downbeat": 105, "offbeat": 90, "ghost": 70, "peak": 110},
        "duration_style":        "blended",
        "octave_jump_frequency": "frequent",
    },

    # ── EDM / Mainstage — sustained sub-bass territory ──
    "big_room_edm": {
        "primary_pattern":       "sidechain_sustained",
        "alternative_pattern":   "downbeat_quarters",
        "variation_pattern":     "rolling_16ths",
        "octave_range":          (24, 36),       # C1–C2 (sub)
        "velocity_dynamics":     {"downbeat": 115, "offbeat": 100, "ghost": 80, "peak": 125},
        "duration_style":        "sustained",
        "octave_jump_frequency": "none",
    },
    "future_rave_mainstage": {
        "primary_pattern":       "sidechain_sustained",
        "alternative_pattern":   "offbeat_8ths",
        "variation_pattern":     "rolling_16ths",
        "octave_range":          (24, 36),
        "velocity_dynamics":     {"downbeat": 115, "offbeat": 100, "ghost": 80, "peak": 125},
        "duration_style":        "sustained",
        "octave_jump_frequency": "occasional",
    },
    "edm_general": {
        "primary_pattern":       "offbeat_8ths",
        "alternative_pattern":   "sidechain_sustained",
        "variation_pattern":     "rolling_16ths",
        "octave_range":          (28, 40),
        "velocity_dynamics":     {"downbeat": 110, "offbeat": 100, "ghost": 75, "peak": 120},
        "duration_style":        "blended",
        "octave_jump_frequency": "occasional",
    },

    # ── Pop / Synthwave ──
    "synthwave": {
        "primary_pattern":       "walking_8ths",
        "alternative_pattern":   "downbeat_quarters",
        "variation_pattern":     "offbeat_8ths",
        "octave_range":          (32, 44),
        "velocity_dynamics":     {"downbeat": 105, "offbeat": 90, "ghost": 75, "peak": 110},
        "duration_style":        "blended",
        "octave_jump_frequency": "occasional",
    },
    "future_bass": {
        "primary_pattern":       "sustained_4bar",
        "alternative_pattern":   "sidechain_sustained",
        "variation_pattern":     "offbeat_8ths",
        "octave_range":          (24, 36),
        "velocity_dynamics":     {"downbeat": 115, "offbeat": 100, "ghost": 80, "peak": 125},
        "duration_style":        "sustained",
        "octave_jump_frequency": "none",
    },
    "dance_pop": {
        "primary_pattern":       "downbeat_quarters",
        "alternative_pattern":   "walking_8ths",
        "variation_pattern":     "offbeat_8ths_flourish",
        "octave_range":          (32, 44),
        "velocity_dynamics":     {"downbeat": 105, "offbeat": 90, "ghost": 70, "peak": 115},
        "duration_style":        "blended",
        "octave_jump_frequency": "occasional",
    },

    # ── Chill ──
    "lo-fi_hip_hop": {
        "primary_pattern":       "swing_quarters",
        "alternative_pattern":   "walking_8ths",
        "variation_pattern":     "dotted_18",
        "octave_range":          (32, 44),
        "velocity_dynamics":     {"downbeat": 85, "offbeat": 75, "ghost": 60, "peak": 95},
        "duration_style":        "blended",
        "octave_jump_frequency": "occasional",
    },
    "ambient": {
        "primary_pattern":       "sustained_4bar",
        "alternative_pattern":   "sidechain_sustained",
        "variation_pattern":     "swing_quarters",
        "octave_range":          (28, 40),
        "velocity_dynamics":     {"downbeat": 80, "offbeat": 70, "ghost": 55, "peak": 90},
        "duration_style":        "sustained",
        "octave_jump_frequency": "none",
    },

    # ── Other ──
    "eurodance": {
        "primary_pattern":       "offbeat_8ths",
        "alternative_pattern":   "downbeat_quarters",
        "variation_pattern":     "rolling_16ths",
        "octave_range":          (28, 40),
        "velocity_dynamics":     {"downbeat": 110, "offbeat": 95, "ghost": 70, "peak": 115},
        "duration_style":        "staccato",
        "octave_jump_frequency": "none",
    },
    "reggaeton": {
        "primary_pattern":       "dotted_18",
        "alternative_pattern":   "syncopated_offbeat",
        "variation_pattern":     "walking_8ths",
        "octave_range":          (28, 40),
        "velocity_dynamics":     {"downbeat": 105, "offbeat": 95, "ghost": 70, "peak": 110},
        "duration_style":        "staccato",
        "octave_jump_frequency": "occasional",
    },
}


# ── Genres where chord progression doesn't drive bass — single-root drone ──
# These genres typically sit on the user's key root for the entire 4-bar
# window. Multi-chord genres derive bass roots from KB progressions.
SINGLE_ROOT_DRONE_GENRES: set[str] = {
    "trance",
    "progressive_trance",
    "techno",
    "driving_techno",
    "peak_time_techno",
    "tech_house",
    "ambient",
}


def get_genre_bass_rules(genre: str) -> dict:
    """Return rules for `genre` with defaults merged in. Never returns None."""
    return {**_DEFAULT_RULES, **GENRE_BASS_RULES.get(genre, {})}


def is_single_root_drone(genre: str) -> bool:
    return genre in SINGLE_ROOT_DRONE_GENRES
