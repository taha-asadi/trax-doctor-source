"""Per-genre mixing targets — Phase 2B.

Authored from streaming-mastered references in each genre. Targets are
indicative, not absolute: a great mix sits within a band around each
value, not on the exact number. The FrequencyBalance / DynamicAnalysis
modules compare user values against these and flag deviations beyond a
±tolerance band.

Field reference per genre:

  target_lufs                  Integrated LUFS the genre lands at on
                                 released, streaming-mastered tracks.
  target_crest_factor_db       Peak-to-RMS ratio. Low = heavily limited.
  target_loudness_range_lu     Short-term LUFS spread across the track.
                                 Below ~5 = squashed; above ~15 = under-
                                 compressed for the genre.
  bass_dominance_target        Fraction of total spectral energy below
                                 ~200 Hz that the genre typically sits at.
  low_to_high_ratio_target     Ratio of (bass + low_mid) energy to
                                 (high_mid + treble). Higher = bass-heavy.
  bass_mono_threshold_hz       Below this freq, stereo should narrow
                                 toward mono for low-end power.
  typical_compression_amount   Human-readable label.
  typical_eq_curve             Short description (what the EQ "shape"
                                 looks like over a long-term spectrum).
  kick_punch_target            Transient peak/RMS in the 40-200 Hz band,
                                 normalized 0-1. Higher = more punch.
  treble_air_target            Energy above 10 kHz, as a fraction of
                                 total. Higher = airier mix.

Tolerance bands used by FrequencyBalance / DynamicAnalysis:

  LUFS         ±2 LUFS = on target, ±4 = mild deviation, beyond = critical
  CREST        ±2 dB = on target
  LR           ±3 LU = on target
  ENERGY (dB)  ±3 dB per band = on target, ±6 = critical
"""

from __future__ import annotations

from typing import Optional


# Tolerance constants — single source of truth.
LUFS_TOLERANCE_ON_TARGET   = 2.0
LUFS_TOLERANCE_MILD        = 4.0
CREST_TOLERANCE_DB         = 2.0
LR_TOLERANCE_LU            = 3.0
BAND_TOLERANCE_DB          = 3.0
BAND_TOLERANCE_DB_CRITICAL = 6.0


# Per-band energy targets (dB, normalized so loudest band ≈ 0 dB).
# These complement the genre target dict — a typical EDM track has
# bass dominant, so bass = 0 dB and treble is several dB below.
# Format: {band: dB-offset-from-loudest}
_BAND_PROFILES: dict[str, dict[str, float]] = {

    # ── Trance family ──────────────────────────────────────────────────
    "progressive_trance": {
        "bass":     0.0,
        "low_mid": -3.0,
        "mid":     -2.0,
        "high_mid":-4.0,
        "treble":  -8.0,
    },
    "trance": {
        "bass":     0.0,
        "low_mid": -3.0,
        "mid":     -2.5,
        "high_mid":-3.5,
        "treble":  -7.0,
    },

    # ── Techno family ──────────────────────────────────────────────────
    "techno": {
        "bass":     0.0,
        "low_mid": -2.5,
        "mid":     -4.0,
        "high_mid":-5.0,
        "treble":  -9.0,
    },
    "melodic_techno": {
        "bass":     0.0,
        "low_mid": -2.0,
        "mid":     -2.5,
        "high_mid":-4.0,
        "treble":  -7.0,
    },
    "peak_time_techno": {
        "bass":     0.0,
        "low_mid": -3.0,
        "mid":     -4.5,
        "high_mid":-5.5,
        "treble":  -9.5,
    },
    "driving_techno": {
        "bass":     0.0,
        "low_mid": -3.0,
        "mid":     -4.5,
        "high_mid":-5.0,
        "treble":  -9.0,
    },

    # ── House family ───────────────────────────────────────────────────
    "deep_house": {
        "bass":     0.0,
        "low_mid": -2.0,
        "mid":     -3.0,
        "high_mid":-5.0,
        "treble":  -7.5,
    },
    "tech_house": {
        "bass":     0.0,
        "low_mid": -3.0,
        "mid":     -3.5,
        "high_mid":-5.0,
        "treble":  -8.5,
    },
    "disco_house": {
        "bass":    -1.0,
        "low_mid": -1.0,
        "mid":      0.0,
        "high_mid":-2.5,
        "treble":  -5.0,
    },

    # ── Big room / future rave ─────────────────────────────────────────
    "big_room_edm": {
        "bass":     0.0,
        "low_mid": -2.5,
        "mid":     -3.0,
        "high_mid":-4.0,
        "treble":  -7.0,
    },
    "future_rave_mainstage": {
        "bass":     0.0,
        "low_mid": -2.5,
        "mid":     -3.5,
        "high_mid":-4.5,
        "treble":  -8.0,
    },
    "eurodance": {
        "bass":    -1.0,
        "low_mid": -1.5,
        "mid":      0.0,
        "high_mid":-2.0,
        "treble":  -5.0,
    },

    # ── Future bass / dance pop ────────────────────────────────────────
    "future_bass": {
        "bass":     0.0,
        "low_mid": -2.5,
        "mid":     -1.5,
        "high_mid":-2.5,
        "treble":  -5.0,
    },
    "dance_pop": {
        "bass":    -1.0,
        "low_mid": -1.5,
        "mid":      0.0,
        "high_mid":-1.5,
        "treble":  -4.0,
    },

    # ── Lo-fi / synthwave / ambient ────────────────────────────────────
    "lo-fi_hip_hop": {
        "bass":     0.0,
        "low_mid": -1.0,
        "mid":     -2.0,
        "high_mid":-6.0,
        "treble":  -12.0,
    },
    "synthwave": {
        "bass":     0.0,
        "low_mid": -2.0,
        "mid":     -2.0,
        "high_mid":-3.0,
        "treble":  -6.5,
    },
    "ambient": {
        "bass":    -2.0,
        "low_mid": -1.0,
        "mid":      0.0,
        "high_mid":-2.5,
        "treble":  -5.0,
    },

    # ── Reggaeton ──────────────────────────────────────────────────────
    "reggaeton": {
        "bass":     0.0,
        "low_mid": -1.5,
        "mid":     -2.0,
        "high_mid":-3.0,
        "treble":  -6.0,
    },

    # ── EDM general fallback ───────────────────────────────────────────
    "edm_general": {
        "bass":     0.0,
        "low_mid": -2.5,
        "mid":     -3.0,
        "high_mid":-4.0,
        "treble":  -7.5,
    },
}


# Per-genre mix targets.
GENRE_MIX_TARGETS: dict[str, dict] = {

    "progressive_trance": {
        "target_lufs":                  -10.0,
        "target_crest_factor_db":       8.0,
        "target_loudness_range_lu":     5.0,
        "bass_dominance_target":        0.40,
        "low_to_high_ratio_target":     1.20,
        "bass_mono_threshold_hz":       120,
        "typical_compression_amount":   "moderate-heavy",
        "typical_eq_curve":             "bass-forward with slight presence boost at 3-5 kHz; treble rolled off above 12 kHz",
        "kick_punch_target":            0.70,
        "treble_air_target":            0.04,
    },

    "trance": {
        "target_lufs":                  -10.0,
        "target_crest_factor_db":       8.0,
        "target_loudness_range_lu":     5.5,
        "bass_dominance_target":        0.38,
        "low_to_high_ratio_target":     1.15,
        "bass_mono_threshold_hz":       120,
        "typical_compression_amount":   "moderate-heavy",
        "typical_eq_curve":             "bass-forward with airy 8-12 kHz lift, slight 250-400 Hz cut to avoid mud",
        "kick_punch_target":            0.65,
        "treble_air_target":            0.05,
    },

    "techno": {
        "target_lufs":                  -9.0,
        "target_crest_factor_db":       7.0,
        "target_loudness_range_lu":     4.5,
        "bass_dominance_target":        0.45,
        "low_to_high_ratio_target":     1.40,
        "bass_mono_threshold_hz":       150,
        "typical_compression_amount":   "heavy",
        "typical_eq_curve":             "bass-dominant, scooped low-mids, narrow upper presence focus around 3-6 kHz",
        "kick_punch_target":            0.80,
        "treble_air_target":            0.03,
    },

    "melodic_techno": {
        "target_lufs":                  -10.0,
        "target_crest_factor_db":       8.0,
        "target_loudness_range_lu":     6.0,
        "bass_dominance_target":        0.40,
        "low_to_high_ratio_target":     1.25,
        "bass_mono_threshold_hz":       130,
        "typical_compression_amount":   "moderate",
        "typical_eq_curve":             "bass-forward with sustained mid presence, gentle high-shelf at 8 kHz",
        "kick_punch_target":            0.70,
        "treble_air_target":            0.04,
    },

    "peak_time_techno": {
        "target_lufs":                  -8.5,
        "target_crest_factor_db":       6.5,
        "target_loudness_range_lu":     4.0,
        "bass_dominance_target":        0.48,
        "low_to_high_ratio_target":     1.50,
        "bass_mono_threshold_hz":       150,
        "typical_compression_amount":   "heavy",
        "typical_eq_curve":             "bass-locked, scooped low-mids, narrow upper presence",
        "kick_punch_target":            0.85,
        "treble_air_target":            0.025,
    },

    "driving_techno": {
        "target_lufs":                  -9.0,
        "target_crest_factor_db":       7.0,
        "target_loudness_range_lu":     4.5,
        "bass_dominance_target":        0.45,
        "low_to_high_ratio_target":     1.40,
        "bass_mono_threshold_hz":       150,
        "typical_compression_amount":   "heavy",
        "typical_eq_curve":             "bass-dominant, modal mids, percussion-forward upper-mids",
        "kick_punch_target":            0.80,
        "treble_air_target":            0.03,
    },

    "deep_house": {
        "target_lufs":                  -10.5,
        "target_crest_factor_db":       9.0,
        "target_loudness_range_lu":     7.0,
        "bass_dominance_target":        0.38,
        "low_to_high_ratio_target":     1.20,
        "bass_mono_threshold_hz":       110,
        "typical_compression_amount":   "moderate",
        "typical_eq_curve":             "warm low-mids, smooth high-shelf, no harshness above 5 kHz",
        "kick_punch_target":            0.65,
        "treble_air_target":            0.045,
    },

    "tech_house": {
        "target_lufs":                  -9.5,
        "target_crest_factor_db":       7.5,
        "target_loudness_range_lu":     5.0,
        "bass_dominance_target":        0.42,
        "low_to_high_ratio_target":     1.30,
        "bass_mono_threshold_hz":       130,
        "typical_compression_amount":   "moderate-heavy",
        "typical_eq_curve":             "tight bass, percussive mids, swing-friendly transient retention",
        "kick_punch_target":            0.75,
        "treble_air_target":            0.035,
    },

    "disco_house": {
        "target_lufs":                  -10.0,
        "target_crest_factor_db":       9.5,
        "target_loudness_range_lu":     7.5,
        "bass_dominance_target":        0.35,
        "low_to_high_ratio_target":     1.05,
        "bass_mono_threshold_hz":       100,
        "typical_compression_amount":   "moderate",
        "typical_eq_curve":             "warm mids dominant (sample-heritage), bright treble, smile-curve adjacent",
        "kick_punch_target":            0.60,
        "treble_air_target":            0.06,
    },

    "big_room_edm": {
        "target_lufs":                  -9.0,
        "target_crest_factor_db":       7.0,
        "target_loudness_range_lu":     4.5,
        "bass_dominance_target":        0.45,
        "low_to_high_ratio_target":     1.30,
        "bass_mono_threshold_hz":       130,
        "typical_compression_amount":   "heavy",
        "typical_eq_curve":             "huge bass + kick, scooped low-mids, lifted 3-5 kHz presence",
        "kick_punch_target":            0.85,
        "treble_air_target":            0.04,
    },

    "future_rave_mainstage": {
        "target_lufs":                  -9.0,
        "target_crest_factor_db":       7.0,
        "target_loudness_range_lu":     4.5,
        "bass_dominance_target":        0.46,
        "low_to_high_ratio_target":     1.35,
        "bass_mono_threshold_hz":       140,
        "typical_compression_amount":   "heavy",
        "typical_eq_curve":             "techno-stripped bass, sparse mids, sharp 2-4 kHz lead presence",
        "kick_punch_target":            0.85,
        "treble_air_target":            0.03,
    },

    "eurodance": {
        "target_lufs":                  -9.0,
        "target_crest_factor_db":       7.5,
        "target_loudness_range_lu":     5.0,
        "bass_dominance_target":        0.38,
        "low_to_high_ratio_target":     1.10,
        "bass_mono_threshold_hz":       120,
        "typical_compression_amount":   "heavy",
        "typical_eq_curve":             "pop-bright, lifted top end, broad mid presence",
        "kick_punch_target":            0.70,
        "treble_air_target":            0.05,
    },

    "future_bass": {
        "target_lufs":                  -9.5,
        "target_crest_factor_db":       8.0,
        "target_loudness_range_lu":     5.5,
        "bass_dominance_target":        0.40,
        "low_to_high_ratio_target":     1.20,
        "bass_mono_threshold_hz":       110,
        "typical_compression_amount":   "moderate-heavy",
        "typical_eq_curve":             "sub-rich, mid-forward leads, sparkly 8-12 kHz top",
        "kick_punch_target":            0.65,
        "treble_air_target":            0.05,
    },

    "dance_pop": {
        "target_lufs":                  -9.0,
        "target_crest_factor_db":       8.0,
        "target_loudness_range_lu":     5.0,
        "bass_dominance_target":        0.36,
        "low_to_high_ratio_target":     1.05,
        "bass_mono_threshold_hz":       100,
        "typical_compression_amount":   "heavy",
        "typical_eq_curve":             "pop-bright, vocal-forward, balanced bass",
        "kick_punch_target":            0.70,
        "treble_air_target":            0.055,
    },

    "lo-fi_hip_hop": {
        "target_lufs":                  -14.0,
        "target_crest_factor_db":       11.0,
        "target_loudness_range_lu":     9.0,
        "bass_dominance_target":        0.42,
        "low_to_high_ratio_target":     1.60,
        "bass_mono_threshold_hz":       110,
        "typical_compression_amount":   "light-moderate",
        "typical_eq_curve":             "warm sub, prominent low-mids, heavily rolled-off highs (vinyl simulation)",
        "kick_punch_target":            0.55,
        "treble_air_target":            0.015,
    },

    "synthwave": {
        "target_lufs":                  -10.5,
        "target_crest_factor_db":       9.0,
        "target_loudness_range_lu":     6.5,
        "bass_dominance_target":        0.38,
        "low_to_high_ratio_target":     1.20,
        "bass_mono_threshold_hz":       110,
        "typical_compression_amount":   "moderate",
        "typical_eq_curve":             "warm analog character, prominent low-mids, smooth presence, gentle high-shelf",
        "kick_punch_target":            0.60,
        "treble_air_target":            0.04,
    },

    "ambient": {
        "target_lufs":                  -16.0,
        "target_crest_factor_db":       12.0,
        "target_loudness_range_lu":     11.0,
        "bass_dominance_target":        0.28,
        "low_to_high_ratio_target":     0.95,
        "bass_mono_threshold_hz":       80,
        "typical_compression_amount":   "light",
        "typical_eq_curve":             "even, sustained, no peaks; treble retains air for texture",
        "kick_punch_target":            0.30,
        "treble_air_target":            0.07,
    },

    "reggaeton": {
        "target_lufs":                  -9.0,
        "target_crest_factor_db":       7.5,
        "target_loudness_range_lu":     5.0,
        "bass_dominance_target":        0.44,
        "low_to_high_ratio_target":     1.30,
        "bass_mono_threshold_hz":       130,
        "typical_compression_amount":   "heavy",
        "typical_eq_curve":             "dembow bass-locked, vocal-forward mids, controlled top end",
        "kick_punch_target":            0.75,
        "treble_air_target":            0.035,
    },

    "edm_general": {
        "target_lufs":                  -10.0,
        "target_crest_factor_db":       8.0,
        "target_loudness_range_lu":     5.5,
        "bass_dominance_target":        0.40,
        "low_to_high_ratio_target":     1.20,
        "bass_mono_threshold_hz":       120,
        "typical_compression_amount":   "moderate-heavy",
        "typical_eq_curve":             "bass-forward, scooped low-mids, present 3-5 kHz, controlled top",
        "kick_punch_target":            0.70,
        "treble_air_target":            0.04,
    },
}


def get_genre_mix_targets(genre: str) -> Optional[dict]:
    """Lookup the target dict for `genre`. Returns the `edm_general`
    fallback when the genre isn't explicitly known."""
    return GENRE_MIX_TARGETS.get(genre) or GENRE_MIX_TARGETS.get("edm_general")


def get_band_profile(genre: str) -> dict[str, float]:
    """Per-band dB-offset profile (loudest band ≈ 0 dB). Returns the
    edm_general fallback when the genre isn't explicitly known."""
    return _BAND_PROFILES.get(genre) or _BAND_PROFILES["edm_general"]


__all__ = [
    "GENRE_MIX_TARGETS",
    "get_genre_mix_targets",
    "get_band_profile",
    "LUFS_TOLERANCE_ON_TARGET",
    "LUFS_TOLERANCE_MILD",
    "CREST_TOLERANCE_DB",
    "LR_TOLERANCE_LU",
    "BAND_TOLERANCE_DB",
    "BAND_TOLERANCE_DB_CRITICAL",
]
