"""Per-genre mastering targets — Phase 2C.

Mastering targets are HOTTER than streaming-platform targets. Modern dance
music masters typically deliver at -9 to -8 LUFS integrated; streaming
platforms then normalize playback to their own targets (-14 LUFS for
Spotify/YouTube/Tidal, -16 for Apple Music). The genre-target column here
is what producers AIM FOR on the master itself — it's how the file sounds
when DJs / club PA / lossless deliveries play it before any normalization.

Schema per genre:
  target_lufs_integrated   The master delivery LUFS for the genre.
  target_lufs_short_term   Typical short-term peak LUFS.
  target_true_peak_dbtp    Inter-sample peak ceiling.
  target_dynamic_range_lu  Loudness range across the track.
  tonal_balance_target     Human-readable label.
  transient_target         'preserved' | 'softened' | 'smashed'
  expected_character       Short character description.
  spectral_signature       Dict of band → dB relative to 1 kHz band.
                              Bands: 20-100Hz, 100-300Hz, 300-1000Hz,
                              1000-3000Hz, 3000-10000Hz, 10000-20000Hz.
"""

from __future__ import annotations

from typing import Optional


# Streaming-platform integrated-loudness targets (LUFS) and inter-sample
# peak ceilings (dBTP). These are the values each platform normalizes
# playback to / requires for delivery.
STREAMING_PLATFORM_TARGETS: dict[str, dict] = {
    "spotify":      {"target_lufs": -14.0, "target_dbtp": -1.0,
                       "normalization": "loudness_normalization"},
    "apple_music":  {"target_lufs": -16.0, "target_dbtp": -1.0,
                       "normalization": "sound_check"},
    "youtube":      {"target_lufs": -14.0, "target_dbtp": -1.0,
                       "normalization": "loudness_normalization"},
    "tidal":        {"target_lufs": -14.0, "target_dbtp": -1.0,
                       "normalization": "loudness_normalization"},
    "soundcloud":   {"target_lufs":  -9.0, "target_dbtp": -1.0,
                       "normalization": "none"},
}


# Reference master tonal-balance curves. Each is a 6-band offset relative
# to the 1 kHz band. Used by tonal_balance.analyze to detect which
# "shape" the user's master most closely matches.
REFERENCE_CURVES: dict[str, dict[str, float]] = {

    # Modern pop master — moderately bass-heavy, presence around 2-5 kHz,
    # tasteful high-shelf above 10 kHz.
    "pop_master": {
        "20-100Hz":     -2.0,
        "100-300Hz":    -1.0,
        "300-1000Hz":   -2.5,
        "1000-3000Hz":   0.0,
        "3000-10000Hz": -1.5,
        "10000-20000Hz":-4.5,
    },

    # Electronic / EDM master — bass-forward, scooped low-mids,
    # tight upper-mid presence, controlled top.
    "electronic_master": {
        "20-100Hz":      0.0,
        "100-300Hz":    -2.0,
        "300-1000Hz":   -3.0,
        "1000-3000Hz":  -1.5,
        "3000-10000Hz": -3.0,
        "10000-20000Hz":-6.5,
    },

    # Acoustic master — even tonal balance, presence in mids,
    # full extension at both ends.
    "acoustic_master": {
        "20-100Hz":     -3.0,
        "100-300Hz":    -1.0,
        "300-1000Hz":    0.0,
        "1000-3000Hz":  -0.5,
        "3000-10000Hz": -2.0,
        "10000-20000Hz":-4.0,
    },

    # Hip-hop master — heavy bass, recessed mids, vocal presence,
    # rolled-off top.
    "hip_hop_master": {
        "20-100Hz":      0.0,
        "100-300Hz":    -1.0,
        "300-1000Hz":   -3.5,
        "1000-3000Hz":  -2.0,
        "3000-10000Hz": -4.0,
        "10000-20000Hz":-7.0,
    },
}


# Per-genre mastering targets.
GENRE_MASTER_TARGETS: dict[str, dict] = {

    "progressive_trance": {
        "target_lufs_integrated":  -9.0,
        "target_lufs_short_term":  -7.0,
        "target_true_peak_dbtp":   -1.0,
        "target_dynamic_range_lu":  5.0,
        "tonal_balance_target":    "moderately bass-heavy with extended highs",
        "transient_target":        "preserved",
        "expected_character":      "punchy and loud with clear stereo imaging",
        "spectral_signature": {
            "20-100Hz":     -2.0,
            "100-300Hz":    -1.5,
            "300-1000Hz":   -3.0,
            "1000-3000Hz":  -3.5,
            "3000-10000Hz": -4.5,
            "10000-20000Hz":-7.0,
        },
    },

    "trance": {
        "target_lufs_integrated":  -9.0,
        "target_lufs_short_term":  -7.0,
        "target_true_peak_dbtp":   -1.0,
        "target_dynamic_range_lu":  5.5,
        "tonal_balance_target":    "bass-forward with airy 8-12 kHz lift",
        "transient_target":        "preserved",
        "expected_character":      "punchy, wide stereo, anthemic",
        "spectral_signature": {
            "20-100Hz":     -1.5,
            "100-300Hz":    -1.5,
            "300-1000Hz":   -3.0,
            "1000-3000Hz":  -3.0,
            "3000-10000Hz": -3.5,
            "10000-20000Hz":-6.0,
        },
    },

    "techno": {
        "target_lufs_integrated":  -8.5,
        "target_lufs_short_term":  -7.0,
        "target_true_peak_dbtp":   -1.0,
        "target_dynamic_range_lu":  4.5,
        "tonal_balance_target":    "bass-dominant, scooped low-mids, narrow upper presence",
        "transient_target":        "preserved",
        "expected_character":      "relentless, bass-locked, dance-floor-loud",
        "spectral_signature": {
            "20-100Hz":     -0.5,
            "100-300Hz":    -1.0,
            "300-1000Hz":   -4.0,
            "1000-3000Hz":  -3.5,
            "3000-10000Hz": -5.5,
            "10000-20000Hz":-9.0,
        },
    },

    "melodic_techno": {
        "target_lufs_integrated":  -9.5,
        "target_lufs_short_term":  -7.5,
        "target_true_peak_dbtp":   -1.0,
        "target_dynamic_range_lu":  6.0,
        "tonal_balance_target":    "bass-forward with sustained mid presence",
        "transient_target":        "preserved",
        "expected_character":      "driving but musical, room for melody to breathe",
        "spectral_signature": {
            "20-100Hz":     -1.5,
            "100-300Hz":    -1.0,
            "300-1000Hz":   -2.5,
            "1000-3000Hz":  -2.5,
            "3000-10000Hz": -4.0,
            "10000-20000Hz":-6.5,
        },
    },

    "peak_time_techno": {
        "target_lufs_integrated":  -8.0,
        "target_lufs_short_term":  -6.5,
        "target_true_peak_dbtp":   -1.0,
        "target_dynamic_range_lu":  4.0,
        "tonal_balance_target":    "bass-locked, scooped low-mids, narrow upper presence",
        "transient_target":        "preserved",
        "expected_character":      "maximum loudness, locked drum motion, club-PA ready",
        "spectral_signature": {
            "20-100Hz":     -0.5,
            "100-300Hz":    -1.5,
            "300-1000Hz":   -4.5,
            "1000-3000Hz":  -3.5,
            "3000-10000Hz": -6.0,
            "10000-20000Hz":-10.0,
        },
    },

    "driving_techno": {
        "target_lufs_integrated":  -8.5,
        "target_lufs_short_term":  -7.0,
        "target_true_peak_dbtp":   -1.0,
        "target_dynamic_range_lu":  4.5,
        "tonal_balance_target":    "bass-dominant, percussion-forward",
        "transient_target":        "preserved",
        "expected_character":      "relentless rhythm, modal mids, dance-floor",
        "spectral_signature": {
            "20-100Hz":     -1.0,
            "100-300Hz":    -1.5,
            "300-1000Hz":   -4.0,
            "1000-3000Hz":  -3.5,
            "3000-10000Hz": -5.5,
            "10000-20000Hz":-9.0,
        },
    },

    "deep_house": {
        "target_lufs_integrated":  -10.0,
        "target_lufs_short_term":  -8.0,
        "target_true_peak_dbtp":   -1.0,
        "target_dynamic_range_lu":  7.0,
        "tonal_balance_target":    "warm low-mids, smooth high-shelf, no harshness",
        "transient_target":        "preserved",
        "expected_character":      "warm, smooth, intimate yet club-ready",
        "spectral_signature": {
            "20-100Hz":     -1.5,
            "100-300Hz":    -1.0,
            "300-1000Hz":   -2.5,
            "1000-3000Hz":  -3.0,
            "3000-10000Hz": -4.0,
            "10000-20000Hz":-6.5,
        },
    },

    "tech_house": {
        "target_lufs_integrated":  -9.0,
        "target_lufs_short_term":  -7.5,
        "target_true_peak_dbtp":   -1.0,
        "target_dynamic_range_lu":  5.0,
        "tonal_balance_target":    "tight bass, percussive mids, swing-friendly",
        "transient_target":        "preserved",
        "expected_character":      "tight, swung, dance-floor pocket",
        "spectral_signature": {
            "20-100Hz":     -1.0,
            "100-300Hz":    -1.5,
            "300-1000Hz":   -3.5,
            "1000-3000Hz":  -3.0,
            "3000-10000Hz": -5.0,
            "10000-20000Hz":-8.0,
        },
    },

    "disco_house": {
        "target_lufs_integrated":  -9.5,
        "target_lufs_short_term":  -7.5,
        "target_true_peak_dbtp":   -1.0,
        "target_dynamic_range_lu":  7.5,
        "tonal_balance_target":    "warm mids dominant, bright treble",
        "transient_target":        "preserved",
        "expected_character":      "bright, sample-heritage warmth, dance-floor energy",
        "spectral_signature": {
            "20-100Hz":     -2.5,
            "100-300Hz":    -1.5,
            "300-1000Hz":   -1.0,
            "1000-3000Hz":  -2.0,
            "3000-10000Hz": -3.5,
            "10000-20000Hz":-5.5,
        },
    },

    "big_room_edm": {
        "target_lufs_integrated":  -8.5,
        "target_lufs_short_term":  -7.0,
        "target_true_peak_dbtp":   -1.0,
        "target_dynamic_range_lu":  4.5,
        "tonal_balance_target":    "huge bass + kick, scooped low-mids, lifted presence",
        "transient_target":        "preserved",
        "expected_character":      "massive, loud, festival-ready",
        "spectral_signature": {
            "20-100Hz":     -1.0,
            "100-300Hz":    -1.5,
            "300-1000Hz":   -3.5,
            "1000-3000Hz":  -2.5,
            "3000-10000Hz": -4.5,
            "10000-20000Hz":-7.5,
        },
    },

    "future_rave_mainstage": {
        "target_lufs_integrated":  -8.5,
        "target_lufs_short_term":  -7.0,
        "target_true_peak_dbtp":   -1.0,
        "target_dynamic_range_lu":  4.5,
        "tonal_balance_target":    "techno-stripped bass, sparse mids, sharp 2-4 kHz lead",
        "transient_target":        "preserved",
        "expected_character":      "mainstage, sharp, techno-meets-trance loudness",
        "spectral_signature": {
            "20-100Hz":     -0.5,
            "100-300Hz":    -1.5,
            "300-1000Hz":   -4.0,
            "1000-3000Hz":  -2.0,
            "3000-10000Hz": -5.0,
            "10000-20000Hz":-9.0,
        },
    },

    "eurodance": {
        "target_lufs_integrated":  -8.5,
        "target_lufs_short_term":  -7.0,
        "target_true_peak_dbtp":   -1.0,
        "target_dynamic_range_lu":  5.0,
        "tonal_balance_target":    "pop-bright, lifted top end, broad mid presence",
        "transient_target":        "preserved",
        "expected_character":      "loud, bright, pop-radio-ready",
        "spectral_signature": {
            "20-100Hz":     -1.5,
            "100-300Hz":    -1.5,
            "300-1000Hz":   -2.5,
            "1000-3000Hz":  -1.5,
            "3000-10000Hz": -3.0,
            "10000-20000Hz":-5.5,
        },
    },

    "future_bass": {
        "target_lufs_integrated":  -9.0,
        "target_lufs_short_term":  -7.0,
        "target_true_peak_dbtp":   -1.0,
        "target_dynamic_range_lu":  5.5,
        "tonal_balance_target":    "sub-rich, mid-forward leads, sparkly top",
        "transient_target":        "preserved",
        "expected_character":      "lush, wide, vibrant",
        "spectral_signature": {
            "20-100Hz":     -1.0,
            "100-300Hz":    -2.0,
            "300-1000Hz":   -2.0,
            "1000-3000Hz":  -1.0,
            "3000-10000Hz": -3.0,
            "10000-20000Hz":-5.5,
        },
    },

    "dance_pop": {
        "target_lufs_integrated":  -9.0,
        "target_lufs_short_term":  -7.0,
        "target_true_peak_dbtp":   -1.0,
        "target_dynamic_range_lu":  5.0,
        "tonal_balance_target":    "pop-bright, vocal-forward, balanced bass",
        "transient_target":        "preserved",
        "expected_character":      "polished, radio-ready, vocal-centric",
        "spectral_signature": {
            "20-100Hz":     -2.0,
            "100-300Hz":    -1.5,
            "300-1000Hz":   -2.0,
            "1000-3000Hz":  -1.0,
            "3000-10000Hz": -2.5,
            "10000-20000Hz":-5.0,
        },
    },

    "lo-fi_hip_hop": {
        "target_lufs_integrated":  -13.0,
        "target_lufs_short_term":  -11.0,
        "target_true_peak_dbtp":   -1.0,
        "target_dynamic_range_lu":  9.0,
        "tonal_balance_target":    "warm sub, prominent low-mids, heavily rolled-off highs",
        "transient_target":        "softened",
        "expected_character":      "warm, dusty, intimate",
        "spectral_signature": {
            "20-100Hz":     -1.0,
            "100-300Hz":     0.0,
            "300-1000Hz":   -1.5,
            "1000-3000Hz":  -2.5,
            "3000-10000Hz": -7.0,
            "10000-20000Hz":-12.0,
        },
    },

    "synthwave": {
        "target_lufs_integrated":  -10.0,
        "target_lufs_short_term":  -8.0,
        "target_true_peak_dbtp":   -1.0,
        "target_dynamic_range_lu":  6.5,
        "tonal_balance_target":    "warm analog character, smooth presence",
        "transient_target":        "preserved",
        "expected_character":      "warm, retro-analog, cinematic",
        "spectral_signature": {
            "20-100Hz":     -1.5,
            "100-300Hz":    -1.0,
            "300-1000Hz":   -2.0,
            "1000-3000Hz":  -2.5,
            "3000-10000Hz": -4.0,
            "10000-20000Hz":-6.5,
        },
    },

    "ambient": {
        "target_lufs_integrated":  -16.0,
        "target_lufs_short_term":  -13.0,
        "target_true_peak_dbtp":   -1.0,
        "target_dynamic_range_lu": 11.0,
        "tonal_balance_target":    "even, sustained, no peaks",
        "transient_target":        "softened",
        "expected_character":      "dynamic, breathing, textural",
        "spectral_signature": {
            "20-100Hz":     -3.0,
            "100-300Hz":    -1.0,
            "300-1000Hz":   -0.5,
            "1000-3000Hz":  -1.5,
            "3000-10000Hz": -3.0,
            "10000-20000Hz":-5.0,
        },
    },

    "reggaeton": {
        "target_lufs_integrated":  -8.5,
        "target_lufs_short_term":  -7.0,
        "target_true_peak_dbtp":   -1.0,
        "target_dynamic_range_lu":  5.0,
        "tonal_balance_target":    "dembow bass-locked, vocal-forward mids",
        "transient_target":        "preserved",
        "expected_character":      "loud, bass-heavy, vocal-forward, dance-floor ready",
        "spectral_signature": {
            "20-100Hz":     -1.0,
            "100-300Hz":    -1.0,
            "300-1000Hz":   -2.5,
            "1000-3000Hz":  -1.5,
            "3000-10000Hz": -4.0,
            "10000-20000Hz":-7.0,
        },
    },

    "edm_general": {
        "target_lufs_integrated":  -9.0,
        "target_lufs_short_term":  -7.0,
        "target_true_peak_dbtp":   -1.0,
        "target_dynamic_range_lu":  5.5,
        "tonal_balance_target":    "bass-forward, scooped low-mids, present 3-5 kHz",
        "transient_target":        "preserved",
        "expected_character":      "modern dance-floor master, loud and clear",
        "spectral_signature": {
            "20-100Hz":     -1.0,
            "100-300Hz":    -1.5,
            "300-1000Hz":   -3.0,
            "1000-3000Hz":  -2.5,
            "3000-10000Hz": -4.5,
            "10000-20000Hz":-7.5,
        },
    },
}


def get_genre_master_targets(genre: str) -> Optional[dict]:
    """Lookup the target dict for `genre`. Falls back to `edm_general`
    when the genre isn't explicitly known."""
    return GENRE_MASTER_TARGETS.get(genre) or GENRE_MASTER_TARGETS.get("edm_general")


__all__ = [
    "GENRE_MASTER_TARGETS",
    "STREAMING_PLATFORM_TARGETS",
    "REFERENCE_CURVES",
    "get_genre_master_targets",
]
