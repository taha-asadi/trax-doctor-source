"""Genre-specific melody rules — Phase 2A.1.4.

Each genre's rule dict shapes the MelodyGenerator's contour selection,
chromaticism, melodic range, and rhythmic density. Combined with the
chord-progression / source-melody-driven logic, the rules ensure each
genre's melodies feel genre-appropriate.

Fields per genre:
  chromaticism_level:  0.0–1.0 — how often non-scale tones are allowed
  preferred_contours:  dict[shape_name → weight] for genre-typical sampling
  melody_range:        (low_midi, high_midi) — typical lead range
  velocity_baseline:   int — base velocity before phrase-position adjustments
  rhythmic_density:    'sparse' | 'medium' | 'dense'
  syncopation:         0.0–1.0 — preferred off-beat-ness in rhythm generation
  duration_style:      'staccato' | 'legato' | 'blended' — note length feel
"""

from __future__ import annotations


# The set of valid contour-shape names referenced in `preferred_contours`
# dicts. Used by tests (and previously by the deleted melody_contours module)
# to validate that genre rules only point at shape names the rest of the
# system understands. Extraction's contour classifier also emits shape names
# from this set into the melodic_contour table.
CONTOUR_SHAPES: frozenset[str] = frozenset({
    "arch",
    "ascending",
    "ascending_with_resolution",
    "descending",
    "descending_with_anticipation",
    "leap_based",
    "plateau",
    "valley",
    "wave",
    "zigzag",
})


_DEFAULT_RULES: dict = {
    "chromaticism_level":  0.10,
    "preferred_contours":  {"arch": 1.0, "ascending_with_resolution": 0.8, "plateau": 0.5},
    "melody_range":        (60, 84),    # C4-C6
    "velocity_baseline":   95,
    "rhythmic_density":    "medium",
    "syncopation":         0.2,
    "duration_style":      "blended",
}


GENRE_MELODY_RULES: dict[str, dict] = {
    # ── Trance family — emotional arcs, modal harmony, repeat-with-evolution
    "trance": {
        "chromaticism_level":  0.05,
        "preferred_contours":  {"arch": 1.0, "ascending_with_resolution": 1.0, "valley": 0.4},
        "melody_range":        (64, 88),
        "velocity_baseline":   100,
        "rhythmic_density":    "medium",
        "syncopation":         0.15,
        "duration_style":      "legato",
    },
    "progressive_trance": {
        "chromaticism_level":  0.08,
        "preferred_contours":  {"arch": 1.0, "ascending_with_resolution": 1.0, "plateau": 0.5},
        "melody_range":        (64, 86),
        "velocity_baseline":   100,
        "rhythmic_density":    "medium",
        "syncopation":         0.15,
        "duration_style":      "legato",
    },

    # ── Techno — minimal melodic content, often plateau/motivic
    "techno": {
        "chromaticism_level":  0.05,
        "preferred_contours":  {"plateau": 1.0, "zigzag": 0.6, "arch": 0.4},
        "melody_range":        (60, 78),
        "velocity_baseline":   95,
        "rhythmic_density":    "sparse",
        "syncopation":         0.3,
        "duration_style":      "staccato",
    },
    "peak_time_techno": {
        "chromaticism_level":  0.05,
        "preferred_contours":  {"plateau": 1.0, "zigzag": 0.8, "ascending": 0.5},
        "melody_range":        (60, 80),
        "velocity_baseline":   100,
        "rhythmic_density":    "medium",
        "syncopation":         0.25,
        "duration_style":      "staccato",
    },
    "driving_techno": {
        "chromaticism_level":  0.10,
        "preferred_contours":  {"zigzag": 1.0, "plateau": 0.6, "arch": 0.4},
        "melody_range":        (60, 80),
        "velocity_baseline":   100,
        "rhythmic_density":    "medium",
        "syncopation":         0.3,
        "duration_style":      "staccato",
    },
    "melodic_techno": {
        "chromaticism_level":  0.15,
        "preferred_contours":  {"arch": 1.0, "ascending_with_resolution": 0.8, "valley": 0.6},
        "melody_range":        (62, 84),
        "velocity_baseline":   95,
        "rhythmic_density":    "medium",
        "syncopation":         0.2,
        "duration_style":      "blended",
    },

    # ── House
    "tech_house": {
        "chromaticism_level":  0.10,
        "preferred_contours":  {"zigzag": 1.0, "plateau": 0.7, "arch": 0.4},
        "melody_range":        (60, 80),
        "velocity_baseline":   95,
        "rhythmic_density":    "medium",
        "syncopation":         0.35,
        "duration_style":      "staccato",
    },
    "deep_house": {
        "chromaticism_level":  0.20,
        "preferred_contours":  {"arch": 1.0, "valley": 0.7, "plateau": 0.5},
        "melody_range":        (60, 82),
        "velocity_baseline":   90,
        "rhythmic_density":    "medium",
        "syncopation":         0.25,
        "duration_style":      "legato",
    },
    "disco_house": {
        "chromaticism_level":  0.25,
        "preferred_contours":  {"ascending": 0.8, "zigzag": 0.8, "arch": 0.7},
        "melody_range":        (62, 82),
        "velocity_baseline":   95,
        "rhythmic_density":    "medium",
        "syncopation":         0.3,
        "duration_style":      "blended",
    },

    # ── EDM / Mainstage
    "big_room_edm": {
        "chromaticism_level":  0.05,
        "preferred_contours":  {"ascending_with_resolution": 1.0, "arch": 0.8, "ascending": 0.6},
        "melody_range":        (64, 88),
        "velocity_baseline":   110,
        "rhythmic_density":    "sparse",
        "syncopation":         0.1,
        "duration_style":      "legato",
    },
    "future_rave_mainstage": {
        "chromaticism_level":  0.10,
        "preferred_contours":  {"ascending_with_resolution": 1.0, "arch": 0.8, "zigzag": 0.4},
        "melody_range":        (64, 86),
        "velocity_baseline":   105,
        "rhythmic_density":    "sparse",
        "syncopation":         0.15,
        "duration_style":      "legato",
    },
    "edm_general": {
        "chromaticism_level":  0.15,
        "preferred_contours":  {"arch": 1.0, "ascending_with_resolution": 0.8, "zigzag": 0.4},
        "melody_range":        (62, 84),
        "velocity_baseline":   100,
        "rhythmic_density":    "medium",
        "syncopation":         0.2,
        "duration_style":      "blended",
    },

    # ── Pop / Synthwave
    "synthwave": {
        "chromaticism_level":  0.05,
        "preferred_contours":  {"ascending_with_resolution": 1.0, "arch": 0.8, "plateau": 0.4},
        "melody_range":        (62, 84),
        "velocity_baseline":   95,
        "rhythmic_density":    "medium",
        "syncopation":         0.15,
        "duration_style":      "legato",
    },
    "future_bass": {
        "chromaticism_level":  0.25,
        "preferred_contours":  {"arch": 1.0, "ascending_with_resolution": 0.9, "valley": 0.5},
        "melody_range":        (64, 86),
        "velocity_baseline":   100,
        "rhythmic_density":    "medium",
        "syncopation":         0.25,
        "duration_style":      "blended",
    },
    "dance_pop": {
        "chromaticism_level":  0.10,
        "preferred_contours":  {"arch": 1.0, "ascending_with_resolution": 1.0, "zigzag": 0.4},
        "melody_range":        (62, 84),
        "velocity_baseline":   100,
        "rhythmic_density":    "medium",
        "syncopation":         0.2,
        "duration_style":      "blended",
    },

    # ── Chill
    "lo-fi_hip_hop": {
        "chromaticism_level":  0.40,    # jazz-influenced
        "preferred_contours":  {"descending_with_anticipation": 1.0, "arch": 0.6, "valley": 0.6, "plateau": 0.4},
        "melody_range":        (60, 78),
        "velocity_baseline":   80,
        "rhythmic_density":    "sparse",
        "syncopation":         0.35,
        "duration_style":      "legato",
    },
    "ambient": {
        "chromaticism_level":  0.15,
        "preferred_contours":  {"plateau": 1.0, "arch": 0.7, "valley": 0.5},
        "melody_range":        (60, 82),
        "velocity_baseline":   75,
        "rhythmic_density":    "sparse",
        "syncopation":         0.1,
        "duration_style":      "legato",
    },

    # ── Other
    "eurodance": {
        "chromaticism_level":  0.10,
        "preferred_contours":  {"ascending_with_resolution": 1.0, "arch": 0.8, "ascending": 0.6},
        "melody_range":        (64, 86),
        "velocity_baseline":   105,
        "rhythmic_density":    "medium",
        "syncopation":         0.2,
        "duration_style":      "legato",
    },
    "reggaeton": {
        "chromaticism_level":  0.20,
        "preferred_contours":  {"zigzag": 1.0, "arch": 0.6, "plateau": 0.4},
        "melody_range":        (60, 80),
        "velocity_baseline":   95,
        "rhythmic_density":    "medium",
        "syncopation":         0.4,
        "duration_style":      "staccato",
    },
}


def get_genre_melody_rules(genre: str) -> dict:
    """Return rules for `genre` merged with defaults — never returns None
    on a known field."""
    return {**_DEFAULT_RULES, **GENRE_MELODY_RULES.get(genre, {})}
