"""Genre signature definitions — Phase 2A.2.

A "style signature" is a measurable trait where being outside the
all-genres norm is the GENRE'S identity, not a problem to fix. Examples:

  - progressive_trance.harmonic_stagnation: 60-80% of bars dominated by
    one chord — that's the modal trance signature, NOT a "weakness".
  - techno.unique_chord_count_low: techno parking on 1-2 chords forever
    is the genre, not stagnation.
  - lo-fi_hip_hop.high_chromaticism: chromatic passing notes are the
    style, not "in-tune problems."

When the comparison engine detects a user value inside a signature's
`ideal_range`, the result is labeled `is_style_signature=True` and goes
into `ComparisonResult.style_signatures` instead of `growth_opportunities`.

Schema per signature entry:
  {
    "is_signature":   bool       # True = intentional trait when in range
    "ideal_range":    (lo, hi)   # the band that confirms the signature
    "description":    str        # producer-friendly explanation
    "dimension_key":  str        # which DimensionComparison this maps to
  }

Genres without explicit signature entries get reasonable defaults
(everything is treated as a growth-opportunity if outside genre norm).
"""

from __future__ import annotations

from typing import Optional


# Dimension keys are the canonical identifiers DimensionComparison uses.
# They map 1:1 to the keys ReferenceComparison emits in its result.

GENRE_SIGNATURES: dict[str, dict[str, dict]] = {

    # ── Trance family ──────────────────────────────────────────────────

    "progressive_trance": {
        "harmonic_stagnation": {
            "is_signature": True,
            "ideal_range": (0.55, 0.85),
            "description": "High harmonic stagnation is the progressive trance signature — parking on one chord through drops is intentional and lets the lead breathe.",
            "dimension_key": "harmonic_stagnation",
        },
        "unique_chord_count": {
            "is_signature": True,
            "ideal_range": (1, 4),
            "description": "Small chord palette (1-4 unique chords across a track) matches the genre — variety would crowd the drops.",
            "dimension_key": "unique_chord_count",
        },
        "bass_syncopation": {
            "is_signature": False,
            "ideal_range": (0.55, 0.85),
            "description": "Driving offbeat bass is the progressive trance energy engine — flat bass kills the propulsion.",
            "dimension_key": "bass_syncopation",
        },
        "voice_leading_common_tone": {
            "is_signature": True,
            "ideal_range": (0.55, 0.85),
            "description": "Common-tone voice leading dominates — the chord changes share notes, that's the smooth trance harmony.",
            "dimension_key": "voice_leading_common_tone",
        },
    },

    "trance": {
        "harmonic_stagnation": {
            "is_signature": True,
            "ideal_range": (0.50, 0.85),
            "description": "Sustained chord parking is the trance signature — the drop builds on a single harmonic anchor.",
            "dimension_key": "harmonic_stagnation",
        },
        "unique_chord_count": {
            "is_signature": True,
            "ideal_range": (1, 5),
            "description": "Trance lives on small chord palettes — 1-5 unique chords across the arrangement is right.",
            "dimension_key": "unique_chord_count",
        },
        "bass_syncopation": {
            "is_signature": False,
            "ideal_range": (0.55, 0.90),
            "description": "Offbeat bass drives trance propulsion.",
            "dimension_key": "bass_syncopation",
        },
    },

    # ── Techno family ──────────────────────────────────────────────────

    "techno": {
        "unique_chord_count": {
            "is_signature": True,
            "ideal_range": (1, 3),
            "description": "Techno parks on 1-3 harmonic ideas across an entire track — the rhythmic and timbral evolution carries the structure, not harmony.",
            "dimension_key": "unique_chord_count",
        },
        "harmonic_stagnation": {
            "is_signature": True,
            "ideal_range": (0.70, 1.00),
            "description": "Harmonic stagnation IS techno — the genre defines itself through rhythmic motion against a static harmonic field.",
            "dimension_key": "harmonic_stagnation",
        },
        "kick_density": {
            "is_signature": False,
            "ideal_range": (3.5, 4.5),
            "description": "Four-on-the-floor is non-negotiable in techno.",
            "dimension_key": "kick_density",
        },
    },

    "melodic_techno": {
        "harmonic_stagnation": {
            "is_signature": True,
            "ideal_range": (0.45, 0.75),
            "description": "Melodic techno keeps moderate harmonic stagnation — repetitive chord cycles with melodic motion on top.",
            "dimension_key": "harmonic_stagnation",
        },
        "bass_syncopation": {
            "is_signature": False,
            "ideal_range": (0.40, 0.70),
            "description": "Driving rolling bass with occasional offbeat accents — the techno propulsion under melody.",
            "dimension_key": "bass_syncopation",
        },
        "voice_leading_common_tone": {
            "is_signature": True,
            "ideal_range": (0.50, 0.80),
            "description": "Smooth common-tone motion under the lead — the genre's harmonic vocabulary leans common-tone, not functional.",
            "dimension_key": "voice_leading_common_tone",
        },
    },

    "peak_time_techno": {
        "kick_density": {
            "is_signature": True,
            "ideal_range": (3.8, 4.2),
            "description": "Locked four-on-the-floor at full density — peak-time techno needs the relentless kick.",
            "dimension_key": "kick_density",
        },
        "harmonic_stagnation": {
            "is_signature": True,
            "ideal_range": (0.75, 1.00),
            "description": "Peak time techno parks on one or two harmonic ideas for the whole drop.",
            "dimension_key": "harmonic_stagnation",
        },
    },

    "driving_techno": {
        "harmonic_stagnation": {
            "is_signature": True,
            "ideal_range": (0.75, 1.00),
            "description": "Driving techno sits on a single modal anchor — the energy comes from rhythm, not harmony.",
            "dimension_key": "harmonic_stagnation",
        },
    },

    # ── House family ───────────────────────────────────────────────────

    "deep_house": {
        "unique_chord_count": {
            "is_signature": True,
            "ideal_range": (2, 5),
            "description": "Deep house uses richer harmony than techno — typically 2-5 chords across a track, often jazz-tinged.",
            "dimension_key": "unique_chord_count",
        },
        "voice_leading_common_tone": {
            "is_signature": True,
            "ideal_range": (0.50, 0.80),
            "description": "Smooth voicings with common-tone connections — the deep house warmth signature.",
            "dimension_key": "voice_leading_common_tone",
        },
        "bass_syncopation": {
            "is_signature": False,
            "ideal_range": (0.40, 0.75),
            "description": "Garage-influenced syncopation in the bass is part of the deep house pocket.",
            "dimension_key": "bass_syncopation",
        },
    },

    "tech_house": {
        "kick_density": {
            "is_signature": True,
            "ideal_range": (3.8, 4.2),
            "description": "Four-on-the-floor with tight pocket — the tech house kick is the spine.",
            "dimension_key": "kick_density",
        },
        "harmonic_stagnation": {
            "is_signature": True,
            "ideal_range": (0.55, 0.90),
            "description": "Tech house parks on minimal harmonic ideas — the swing and pocket carry the track.",
            "dimension_key": "harmonic_stagnation",
        },
    },

    "disco_house": {
        "unique_chord_count": {
            "is_signature": True,
            "ideal_range": (3, 8),
            "description": "Disco house carries real chord progressions from its sample heritage — 3-8 unique chords with functional motion.",
            "dimension_key": "unique_chord_count",
        },
    },

    # ── Big room / Future rave / Eurodance ─────────────────────────────

    "big_room_edm": {
        "unique_chord_count": {
            "is_signature": True,
            "ideal_range": (3, 6),
            "description": "Big room uses i-VI-VII-V style trance progressions, typically 3-6 chords.",
            "dimension_key": "unique_chord_count",
        },
        "kick_density": {
            "is_signature": True,
            "ideal_range": (3.8, 4.2),
            "description": "Four-on-the-floor with the genre's signature massive sidechained kick.",
            "dimension_key": "kick_density",
        },
    },

    "future_rave_mainstage": {
        "kick_density": {
            "is_signature": True,
            "ideal_range": (3.8, 4.2),
            "description": "Future rave keeps the four-on-the-floor with techno-stripped harmony.",
            "dimension_key": "kick_density",
        },
        "harmonic_stagnation": {
            "is_signature": True,
            "ideal_range": (0.65, 0.95),
            "description": "Future rave parks on a single harmonic anchor — the drop is rhythm and timbre, not harmonic motion.",
            "dimension_key": "harmonic_stagnation",
        },
    },

    "eurodance": {
        "unique_chord_count": {
            "is_signature": True,
            "ideal_range": (3, 5),
            "description": "Eurodance uses pop-style 3-5 chord cycles — i-VI-III-VII and similar progressions.",
            "dimension_key": "unique_chord_count",
        },
    },

    # ── Future bass / Dance pop ────────────────────────────────────────

    "future_bass": {
        "unique_chord_count": {
            "is_signature": True,
            "ideal_range": (4, 8),
            "description": "Future bass uses lush, chord-driven progressions — 4-8 unique chords is the texture.",
            "dimension_key": "unique_chord_count",
        },
        "voice_leading_common_tone": {
            "is_signature": True,
            "ideal_range": (0.45, 0.75),
            "description": "Smooth voicings and lots of common tones — the future bass harmonic warmth.",
            "dimension_key": "voice_leading_common_tone",
        },
    },

    "dance_pop": {
        "unique_chord_count": {
            "is_signature": True,
            "ideal_range": (3, 6),
            "description": "Dance pop sits on 3-6 chord pop progressions — the verses and choruses share material.",
            "dimension_key": "unique_chord_count",
        },
    },

    # ── Lo-fi hip hop ──────────────────────────────────────────────────

    "lo-fi_hip_hop": {
        "unique_chord_count": {
            "is_signature": True,
            "ideal_range": (3, 7),
            "description": "Lo-fi leans on jazz-tinged 7-chord vocabulary with multiple substitutions per phrase.",
            "dimension_key": "unique_chord_count",
        },
        "kick_density": {
            "is_signature": False,
            "ideal_range": (1.5, 3.0),
            "description": "Lo-fi kicks are sparser than house — pockets of breath between hits.",
            "dimension_key": "kick_density",
        },
    },

    # ── Synthwave ──────────────────────────────────────────────────────

    "synthwave": {
        "unique_chord_count": {
            "is_signature": True,
            "ideal_range": (3, 6),
            "description": "Synthwave carries 80s pop progressions — 3-6 chord movements with strong root motion.",
            "dimension_key": "unique_chord_count",
        },
    },

    # ── Ambient ────────────────────────────────────────────────────────

    "ambient": {
        "kick_density": {
            "is_signature": True,
            "ideal_range": (0, 1.0),
            "description": "Ambient may have no kick at all — pulse and texture replace beat-driven structure.",
            "dimension_key": "kick_density",
        },
        "harmonic_stagnation": {
            "is_signature": True,
            "ideal_range": (0.50, 1.00),
            "description": "Ambient lives on sustained pads and slow harmonic motion — stagnation is the form.",
            "dimension_key": "harmonic_stagnation",
        },
    },

    # ── Reggaeton ──────────────────────────────────────────────────────

    "reggaeton": {
        "bass_syncopation": {
            "is_signature": True,
            "ideal_range": (0.50, 0.85),
            "description": "Dembow syncopation is the reggaeton spine.",
            "dimension_key": "bass_syncopation",
        },
    },
}


def _slugify_genre(genre: str) -> str:
    # genre_detector emits display-form keys ("Progressive Trance");
    # GENRE_SIGNATURES uses snake_case slugs ("progressive_trance"). Same
    # normalization rule as ReferenceComparison._slugify_genre — kept
    # local to avoid a sideways import.
    return genre.strip().lower().replace(" ", "_").replace("-", "_")


def get_signature(genre: str, dimension_key: str) -> Optional[dict]:
    """Return the signature entry for (genre, dimension), or None if no
    explicit signature is defined. Unknown signatures default to
    not-signature (treated as growth-opportunity if outside KB norm)."""
    return GENRE_SIGNATURES.get(_slugify_genre(genre), {}).get(dimension_key)


def is_in_signature_range(genre: str, dimension_key: str,
                            user_value: float) -> bool:
    """True iff `genre` declares this dimension a signature AND user_value
    falls inside the ideal_range. False otherwise (including the case
    where no signature is defined)."""
    sig = get_signature(genre, dimension_key)
    if not sig or not sig.get("is_signature"):
        return False
    lo, hi = sig["ideal_range"]
    return lo <= user_value <= hi
