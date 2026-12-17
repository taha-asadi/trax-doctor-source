"""Genre-specific voicing preferences for the chord reharmonizer.

Each genre's rule dict shapes how the three voicing strategies render
their MIDI output. Rules are applied after a voicing strategy returns
its raw pitch list; the rules can drop, double, or substitute pitches.

Rule fields (all optional, sensible defaults applied when absent):
  preferred_extensions: list[int]   - extensions the genre favors
                                       (e.g. [7, 9] for trance; [9, 11] for synthwave)
  avoid_3rd_in_bass:    bool        - drop the 3rd if it's the lowest pitch
                                       (root + 5th + 7th in the bass is more
                                       genre-typical than root + 3rd + 5th)
  voicing_spread_octaves: float     - target spread in octaves
                                       (informational — strategies set the
                                        actual range; rule documents intent)
  prefer_sus:           bool        - hint toward sus2/sus4 substitutions
                                       (not enforced in v1; passed to caller
                                        for variation-naming purposes)
  double_root_octave:   bool        - add a root pitch an octave above the
                                       highest current pitch (rich pad sound)
  rhythmic_intent:      str         - "sustained" | "stab" | "pumping"
                                       (informational; rhythmic_patterns.py
                                        is the actual source of truth)
"""

from __future__ import annotations


# Default rules — genres without an explicit entry inherit these
_DEFAULT_RULES: dict = {
    "preferred_extensions":   [7, 9],
    "avoid_3rd_in_bass":      False,
    "voicing_spread_octaves": 2.0,
    "prefer_sus":             False,
    "double_root_octave":     False,
    "rhythmic_intent":        "sustained",
}


GENRE_VOICING_RULES: dict[str, dict] = {
    # ── Trance family — modal harmony, 9ths/11ths dominant, no leading-tone
    "trance": {
        "preferred_extensions":   [7, 9, 11],
        "avoid_3rd_in_bass":      True,
        "voicing_spread_octaves": 2.5,
        "double_root_octave":     True,
        "rhythmic_intent":        "sustained",
    },
    "progressive_trance": {
        "preferred_extensions":   [7, 9, 11],
        "avoid_3rd_in_bass":      True,
        "voicing_spread_octaves": 2.5,
        "double_root_octave":     True,
        "rhythmic_intent":        "sustained",
    },

    # ── Techno family — sparse voicings, often just root + 5th + 7th
    "techno": {
        "preferred_extensions":   [7],
        "avoid_3rd_in_bass":      True,
        "voicing_spread_octaves": 1.5,
        "rhythmic_intent":        "stab",
    },
    "peak_time_techno": {
        "preferred_extensions":   [7],
        "avoid_3rd_in_bass":      True,
        "voicing_spread_octaves": 1.5,
        "rhythmic_intent":        "stab",
    },
    "driving_techno": {
        "preferred_extensions":   [7, 9],
        "avoid_3rd_in_bass":      True,
        "voicing_spread_octaves": 2.0,
        "rhythmic_intent":        "stab",
    },
    "melodic_techno": {
        "preferred_extensions":   [7, 9],
        "avoid_3rd_in_bass":      True,
        "voicing_spread_octaves": 2.5,
        "double_root_octave":     True,
        "rhythmic_intent":        "sustained",
    },

    # ── House family
    "tech_house": {
        "preferred_extensions":   [7, 9],
        "avoid_3rd_in_bass":      False,
        "voicing_spread_octaves": 1.5,
        "rhythmic_intent":        "stab",
    },
    "deep_house": {
        "preferred_extensions":   [7, 9, 11],
        "avoid_3rd_in_bass":      False,
        "voicing_spread_octaves": 2.0,
        "rhythmic_intent":        "sustained",
    },
    "disco_house": {
        "preferred_extensions":   [7, 9],
        "avoid_3rd_in_bass":      False,
        "voicing_spread_octaves": 2.0,
        "rhythmic_intent":        "stab",
    },

    # ── EDM / Mainstage — wide, sidechained
    "big_room_edm": {
        "preferred_extensions":   [9],
        "avoid_3rd_in_bass":      True,
        "voicing_spread_octaves": 3.0,
        "double_root_octave":     True,
        "rhythmic_intent":        "pumping",
    },
    "future_rave_mainstage": {
        "preferred_extensions":   [9, 11],
        "avoid_3rd_in_bass":      True,
        "voicing_spread_octaves": 3.0,
        "double_root_octave":     True,
        "rhythmic_intent":        "pumping",
    },
    "edm_general": {
        "preferred_extensions":   [9],
        "avoid_3rd_in_bass":      False,
        "voicing_spread_octaves": 2.5,
        "rhythmic_intent":        "sustained",
    },

    # ── Pop / Synthwave — sus chords, parallel motion
    "synthwave": {
        "preferred_extensions":   [9, 11],
        "avoid_3rd_in_bass":      False,
        "voicing_spread_octaves": 1.5,
        "prefer_sus":             True,
        "rhythmic_intent":        "sustained",
    },
    "future_bass": {
        "preferred_extensions":   [9, 11, 13],
        "avoid_3rd_in_bass":      False,
        "voicing_spread_octaves": 2.5,
        "double_root_octave":     True,
        "rhythmic_intent":        "sustained",
    },
    "dance_pop": {
        "preferred_extensions":   [9],
        "avoid_3rd_in_bass":      False,
        "voicing_spread_octaves": 2.0,
        "rhythmic_intent":        "sustained",
    },

    # ── Chill family
    "lo-fi_hip_hop": {
        "preferred_extensions":   [7, 9, 11, 13],
        "avoid_3rd_in_bass":      False,
        "voicing_spread_octaves": 2.0,
        "prefer_sus":             True,
        "rhythmic_intent":        "sustained",
    },
    "ambient": {
        "preferred_extensions":   [9, 11],
        "avoid_3rd_in_bass":      True,
        "voicing_spread_octaves": 3.0,
        "double_root_octave":     True,
        "rhythmic_intent":        "sustained",
    },

    # ── Other
    "eurodance": {
        "preferred_extensions":   [7, 9],
        "avoid_3rd_in_bass":      False,
        "voicing_spread_octaves": 2.0,
        "rhythmic_intent":        "stab",
    },
    "reggaeton": {
        "preferred_extensions":   [7],
        "avoid_3rd_in_bass":      False,
        "voicing_spread_octaves": 2.0,
        "rhythmic_intent":        "stab",
    },
}


def get_genre_voicing_rules(genre: str) -> dict:
    """Return the rule dict for `genre`, falling back to defaults when
    no genre-specific entry exists."""
    return {**_DEFAULT_RULES, **GENRE_VOICING_RULES.get(genre, {})}


def apply_genre_rules(pitches: list[int], rules: dict) -> list[int]:
    """Apply genre-rule transformations to a raw pitch list.

    Currently applies:
      - double_root_octave: add a root pitch one octave above the highest
                            current pitch (sourced from the lowest pitch's
                            pitch class)
      - avoid_3rd_in_bass:  documented preference; v1 no-op because the
                            voicing strategies always put the root in the
                            bass already (chord_pitches starts at root).
                            Real inversion-aware bass selection lands when
                            chord_pitches gains inversion support.
    Returns a new sorted list.
    """
    if not pitches:
        return pitches
    pitches = sorted(set(pitches))

    # avoid_3rd_in_bass: see docstring. No transformation in v1.

    if rules.get("double_root_octave"):
        # The "root" is the lowest pitch's pitch class; double it one octave
        # above the highest existing pitch
        root_pc = pitches[0] % 12
        top_octave = (pitches[-1] // 12) + 1
        candidate = top_octave * 12 + root_pc
        if candidate not in pitches and candidate <= 120:
            pitches = sorted(pitches + [candidate])

    return pitches
