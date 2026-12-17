"""Comparison narratives — Phase 2A.2.

Produces producer-friendly plain-language interpretation and
actionable-suggestion text for a DimensionComparison.

Templates are organized by:
  dimension_key   → which measurement (e.g. "bass_syncopation")
  position        → "within_range" | "below_range" | "above_range" |
                    "extreme_low" | "extreme_high"

A small set of well-anchored dimensions has rich text. Anything not
explicitly covered falls back to a generic position-based template that
still references the user's value + KB norm.
"""

from __future__ import annotations

from typing import Optional


# ── Generic templates (the fallback path) ──────────────────────────────────

_GENERIC_INSIGHTS = {
    "within_range":   "Your {dimension_name_lower} ({user_value}) sits comfortably inside the {genre_human} norm ({p25}-{p75}). This is the genre's typical zone.",
    "below_range":    "Your {dimension_name_lower} ({user_value}) is below the {genre_human} norm ({p25}-{p75}). The genre typically runs higher.",
    "above_range":    "Your {dimension_name_lower} ({user_value}) is above the {genre_human} norm ({p25}-{p75}). The genre typically runs lower.",
    "extreme_low":    "Your {dimension_name_lower} ({user_value}) is well below the {genre_human} norm ({p25}-{p75}) — uncommon enough to be worth a sanity check.",
    "extreme_high":   "Your {dimension_name_lower} ({user_value}) is well above the {genre_human} norm ({p25}-{p75}) — uncommon enough to be worth a sanity check.",
}

_GENERIC_SUGGESTIONS = {
    "below_range":  "Move {dimension_name_lower} toward at least {p25} to land inside the genre's typical zone.",
    "above_range":  "Pull {dimension_name_lower} down toward {p75} or below if you want to sit closer to the genre's typical zone.",
    "extreme_low":  "{dimension_name_lower} is far below the genre's typical zone — likely an outlier choice. Decide if it's intentional or a measurement artifact.",
    "extreme_high": "{dimension_name_lower} is far above the genre's typical zone — likely an outlier choice. Decide if it's intentional or a measurement artifact.",
}


# ── Per-dimension templates (override generic) ─────────────────────────────

_TEMPLATES: dict[str, dict[str, str]] = {

    # ── Harmonic ────────────────────────────────────────────────────────

    "unique_chord_count": {
        "within_range":  "Your chord palette ({user_value} unique chords) sits inside the {genre_human} norm of {p25}-{p75}. The palette size fits the genre's harmonic language.",
        "below_range":   "Your chord palette ({user_value} unique chords) is small for {genre_human} — the genre norm is {p25}-{p75}. Track may feel harmonically thin unless that minimalism is intentional.",
        "above_range":   "Your chord palette ({user_value} unique chords) is large for {genre_human} — the genre norm is {p25}-{p75}. Variety can crowd dance-floor structures; consider whether the changes support the energy.",
        "extreme_low":   "You're sitting on {user_value} unique chord{s} across the whole track. {genre_human} norm is {p25}-{p75}. Verify the analyzer caught all harmonic content.",
        "extreme_high":  "{user_value} unique chords is far above {genre_human} norm ({p25}-{p75}). For dance-floor genres, this often signals over-arrangement.",
    },

    "harmonic_stagnation": {
        "within_range":  "Your harmonic stagnation ({user_pct}) matches the {genre_human} signature — drops are anchored on a single chord while motion comes from rhythm and timbre.",
        "below_range":   "Your harmonic stagnation ({user_pct}) is below the {genre_human} norm ({p25_pct}-{p75_pct}). Your drops cycle through more chords than typical for the genre.",
        "above_range":   "Your harmonic stagnation ({user_pct}) is above the {genre_human} norm ({p25_pct}-{p75_pct}). Drops park on one chord longer than typical — fine if that's the texture you want.",
        "extreme_low":   "Your drops change chords frequently ({user_pct} stagnation). This is unusual for {genre_human} ({p25_pct}-{p75_pct}) — verify the harmonic motion serves the genre.",
        "extreme_high":  "Your track is harmonically locked ({user_pct} stagnation) — heavier than {genre_human} norm ({p25_pct}-{p75_pct}). Sometimes the genre signature, sometimes a missing breakdown.",
    },

    "voice_leading_common_tone": {
        "within_range":  "Common-tone voice leading at {user_pct} matches the {genre_human} norm ({p25_pct}-{p75_pct}). Chord transitions share notes — that's the smooth harmonic surface the genre uses.",
        "below_range":   "Common-tone voice leading at {user_pct} is below {genre_human} norm ({p25_pct}-{p75_pct}). More leaping/parallel motion than typical; can make the harmony feel less connected.",
        "above_range":   "Common-tone voice leading at {user_pct} is above {genre_human} norm ({p25_pct}-{p75_pct}). Extra-smooth transitions — usually fine, can feel sleepy if overdone.",
    },

    # ── Rhythmic ────────────────────────────────────────────────────────

    "bass_syncopation": {
        "within_range":  "Bass syncopation at {user_value} sits in the {genre_human} norm ({p25}-{p75}). The bass is propelling in the genre's typical pocket.",
        "below_range":   "Bass syncopation at {user_value} is below {genre_human} norm ({p25}-{p75}). The bass sits more on-grid than typical — may make the track feel less driving. Consider offbeat 16th-note accents or syncopated rests.",
        "above_range":   "Bass syncopation at {user_value} is above {genre_human} norm ({p25}-{p75}). The bass leans heavily off-grid. Energetic, but watch that the offbeats don't fight the kick.",
        "extreme_low":   "Bass syncopation is at {user_value} — almost fully on-grid. {genre_human} norm is {p25}-{p75}. The line will read as rhythmically static.",
        "extreme_high":  "Bass syncopation at {user_value} is far above {genre_human} norm ({p25}-{p75}). Could be a measurement artifact (very sparse line scoring artificially high) or a genuinely unusual pattern.",
    },

    "bass_density": {
        "within_range":  "Bass density at {user_value} notes/bar matches the {genre_human} norm ({p25}-{p75}).",
        "below_range":   "Bass density at {user_value} notes/bar is below {genre_human} norm ({p25}-{p75}). Sparser line than typical — may feel underwritten unless the rest of the low end carries.",
        "above_range":   "Bass density at {user_value} notes/bar is above {genre_human} norm ({p25}-{p75}). Busy line — make sure it doesn't crowd the kick or the lead.",
    },

    "kick_density": {
        "within_range":  "Kick density at {user_value} notes/bar matches the {genre_human} norm.",
        "below_range":   "Kick density at {user_value} notes/bar is below {genre_human} norm ({p25}-{p75}). Sparser than typical.",
        "above_range":   "Kick density at {user_value} notes/bar is above {genre_human} norm ({p25}-{p75}). Denser than typical.",
    },

    "bpm": {
        "within_range":  "Tempo at {user_value} BPM is right in the {genre_human} window ({p25}-{p75}).",
        "below_range":   "Tempo at {user_value} BPM sits below the {genre_human} window ({p25}-{p75}). Confirm intent or pitch-adjust toward the genre's typical range.",
        "above_range":   "Tempo at {user_value} BPM sits above the {genre_human} window ({p25}-{p75}). Confirm intent or pitch-adjust toward the genre's typical range.",
    },

    # ── Structural ──────────────────────────────────────────────────────

    "section_count": {
        "within_range":  "Section count ({user_value}) matches the {genre_human} norm ({p25}-{p75}). Arrangement structure is in the genre's typical range.",
        "below_range":   "Section count ({user_value}) is below {genre_human} norm ({p25}-{p75}). Fewer arrangement events than typical — the track may feel under-arranged for a release.",
        "above_range":   "Section count ({user_value}) is above {genre_human} norm ({p25}-{p75}). More arrangement events than typical — make sure each section earns its place.",
    },

    "total_bars": {
        "within_range":  "Track length ({user_value} bars) sits inside the {genre_human} norm ({p25}-{p75}).",
        "below_range":   "Track length ({user_value} bars) is below {genre_human} norm ({p25}-{p75}). Short for a release in this genre.",
        "above_range":   "Track length ({user_value} bars) is above {genre_human} norm ({p25}-{p75}). Long; verify each minute earns its place.",
    },

    # ── Production ──────────────────────────────────────────────────────

    "track_count": {
        "within_range":  "Track count ({user_value}) matches the {genre_human} norm ({p25}-{p75}) — production density is appropriate.",
        "below_range":   "Track count ({user_value}) is below the {genre_human} norm ({p25}-{p75}). Track may be under-layered for a release. Verify each role is covered (bass, sub, kick, lead, pad, atmosphere).",
        "above_range":   "Track count ({user_value}) is above the {genre_human} norm ({p25}-{p75}). Audit for redundant layers — multiple layers carrying the same role often muddy the mix.",
    },

    "eq_coverage": {
        "within_range":  "EQ coverage at {user_value} tracks matches the {genre_human} norm ({p25}-{p75}).",
        "below_range":   "EQ coverage at {user_value} tracks is below {genre_human} norm ({p25}-{p75}). Under-processed compared to typical releases — likely missing surgical EQ on key elements.",
        "above_range":   "EQ coverage at {user_value} tracks is above {genre_human} norm ({p25}-{p75}). Heavily processed — fine if intentional, but verify each EQ is doing real work.",
    },

    "compression_coverage": {
        "within_range":  "Compression coverage at {user_value} tracks matches the {genre_human} norm ({p25}-{p75}).",
        "below_range":   "Compression coverage at {user_value} tracks is below {genre_human} norm ({p25}-{p75}). Under-compressed compared to typical releases — drum punch and bass weight likely suffer.",
        "above_range":   "Compression coverage at {user_value} tracks is above {genre_human} norm ({p25}-{p75}). Heavily compressed — fine if intentional, but verify each compressor earns its place.",
    },
}


# ── Suggestion overrides ────────────────────────────────────────────────────

_SUGGESTION_OVERRIDES: dict[str, dict[str, str]] = {
    "bass_syncopation": {
        "below_range":   "Add offbeat 16th-note accents on the 'and' of beats 1 and 3, or rest on the downbeat with a pickup into beat 2. Aim for syncopation ≥ {p25}.",
        "extreme_low":   "Re-write the bass with offbeats — current pattern is almost fully on-grid, far from the {genre_human} pocket.",
    },
    "harmonic_stagnation": {
        "below_range":   "If you want to land deeper in {genre_human} territory, hold one chord across more bars. Try 4-8 bars on a single chord in the drop before the next movement.",
        "above_range":   "Add a chord change every 4-8 bars in the breakdown to inject motion if the track feels harmonically locked.",
    },
    "unique_chord_count": {
        "above_range":   "Audit whether all {user_value} chords serve the track. Consolidating to {p75} or fewer would land closer to the {genre_human} signature.",
        "below_range":   "Add 1-2 modal substitutions (bVII, ii→V) in your breakdowns to lift to at least {p25} unique chords.",
    },
    "track_count": {
        "below_range":   "Layer in the missing roles. {genre_human} releases typically run {p25}-{p75} tracks — current {user_value} suggests missing atmosphere/percussion/layer work.",
    },
    "eq_coverage": {
        "below_range":   "Add EQ to at least the bass, kick, lead, and pads — current {user_value} tracks with EQ is below the {genre_human} typical of {p25}-{p75}.",
    },
    "compression_coverage": {
        "below_range":   "Add compression to drums and bass — current {user_value} tracks with compression is below {genre_human} norm of {p25}-{p75}.",
    },
}


# ── Helpers ─────────────────────────────────────────────────────────────────

def _format_pct(v: float) -> str:
    return f"{int(round(v * 100))}%"


def _format_value(v) -> str:
    if isinstance(v, float):
        if 0.0 <= v <= 1.0 and v != int(v):
            return f"{v:.2f}"
        return f"{v:.1f}".rstrip("0").rstrip(".") if "." in f"{v:.1f}" else f"{int(v)}"
    return str(v)


def _genre_human(genre: str) -> str:
    return genre.replace("_", " ")


def _format_kwargs(dimension_name: str, dimension_key: str, genre: str,
                     user_value, p25: float, p50: float, p75: float) -> dict:
    return {
        "dimension_name":       dimension_name,
        "dimension_name_lower": dimension_name.lower(),
        "user_value":           _format_value(user_value),
        "user_pct":             _format_pct(user_value) if isinstance(user_value, float) else _format_value(user_value),
        "p25":                  _format_value(p25),
        "p50":                  _format_value(p50),
        "p75":                  _format_value(p75),
        "p25_pct":              _format_pct(p25) if isinstance(p25, float) else _format_value(p25),
        "p50_pct":              _format_pct(p50) if isinstance(p50, float) else _format_value(p50),
        "p75_pct":              _format_pct(p75) if isinstance(p75, float) else _format_value(p75),
        "genre":                genre,
        "genre_human":          _genre_human(genre),
        "s":                    "" if user_value == 1 else "s",
    }


def insight_for(dimension_key: str, dimension_name: str, *,
                  position: str, user_value, p25: float, p50: float, p75: float,
                  genre: str,
                  is_signature: bool = False,
                  signature_description: Optional[str] = None,
                  ) -> str:
    """Produce a plain-language insight string for a comparison result."""
    # Signature hits get their own dedicated line — overrides position template.
    if is_signature and signature_description:
        return signature_description

    fmt = _format_kwargs(dimension_name, dimension_key, genre,
                           user_value, p25, p50, p75)
    template = _TEMPLATES.get(dimension_key, {}).get(position) \
              or _GENERIC_INSIGHTS.get(position, _GENERIC_INSIGHTS["within_range"])
    try:
        return template.format(**fmt)
    except (KeyError, ValueError) as e:
        # Defensive — if a template references a missing key, fall back to generic.
        return _GENERIC_INSIGHTS[position].format(**fmt)


def suggestion_for(dimension_key: str, dimension_name: str, *,
                     position: str, user_value, p25: float, p50: float, p75: float,
                     genre: str,
                     is_signature: bool = False,
                     ) -> Optional[str]:
    """Return an actionable suggestion when the user is outside genre norm
    AND the dimension isn't a confirmed signature hit. Returns None when
    no suggestion applies (in-range, signature-confirmed, or template-missing)."""
    if is_signature:
        return None
    if position == "within_range":
        return None

    fmt = _format_kwargs(dimension_name, dimension_key, genre,
                           user_value, p25, p50, p75)
    template = _SUGGESTION_OVERRIDES.get(dimension_key, {}).get(position) \
              or _GENERIC_SUGGESTIONS.get(position)
    if not template:
        return None
    try:
        return template.format(**fmt)
    except (KeyError, ValueError):
        return _GENERIC_SUGGESTIONS.get(position, "").format(**fmt) or None
