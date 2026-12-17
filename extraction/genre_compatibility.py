"""Cross-genre compatibility matrix for the Nitonia indexer.

When a generator can't find a sample/preset/MIDI matching the user's
detected genre, it falls back to musically-related genres. The matrix
below encodes that fallback graph.

For each primary genre, `compatible_genres` is an ordered list — the genre
itself first, then progressively more distant relatives. NitoniaQuery uses
the index of each compatible genre as a "distance score" for ranking.

The matrix is hand-authored from Taha's domain expertise. Future work
could derive it statistically from pattern overlap in the knowledge base,
but v1 hardcoded is fine.
"""

from __future__ import annotations


COMPATIBILITY_MATRIX: dict[str, list[str]] = {
    # ── Trance family ──
    "trance":                ["trance", "progressive_trance", "ambient", "melodic_techno"],
    "progressive_trance":    ["progressive_trance", "trance", "melodic_techno", "future_bass"],

    # ── Techno family ──
    "techno":                ["techno", "peak_time_techno", "driving_techno", "tech_house"],
    "peak_time_techno":      ["peak_time_techno", "techno", "driving_techno", "tech_house"],
    "driving_techno":        ["driving_techno", "techno", "peak_time_techno", "melodic_techno"],
    "melodic_techno":        ["melodic_techno", "driving_techno", "deep_house", "progressive_trance"],

    # ── House family ──
    "tech_house":            ["tech_house", "deep_house", "driving_techno", "techno"],
    "deep_house":            ["deep_house", "tech_house", "melodic_techno", "disco_house"],
    "disco_house":           ["disco_house", "deep_house", "tech_house", "dance_pop"],

    # ── EDM / Mainstage family ──
    "big_room_edm":          ["big_room_edm", "future_rave_mainstage", "edm_general", "dance_pop"],
    "future_rave_mainstage": ["future_rave_mainstage", "big_room_edm", "edm_general", "progressive_trance"],
    "edm_general":           ["edm_general", "big_room_edm", "future_rave_mainstage", "dance_pop"],

    # ── Pop / Synthwave family ──
    "synthwave":             ["synthwave", "future_bass", "dance_pop", "lo-fi_hip_hop"],
    "future_bass":           ["future_bass", "synthwave", "dance_pop", "progressive_trance"],
    "dance_pop":             ["dance_pop", "synthwave", "future_bass", "edm_general"],

    # ── Chill / Ambient family ──
    "lo-fi_hip_hop":         ["lo-fi_hip_hop", "ambient", "synthwave", "deep_house"],
    "ambient":               ["ambient", "lo-fi_hip_hop", "melodic_techno", "trance"],

    # ── Other ──
    "eurodance":             ["eurodance", "big_room_edm", "dance_pop", "future_rave_mainstage"],
    "reggaeton":             ["reggaeton", "dance_pop", "deep_house", "tech_house"],
}


# ── Template-name → genre fallback (Nitonia indexer) ───────────────────────
# When the indexer can't derive a genre from filename bracket suffix or
# Production Suite folder name, it scans the file path for any template
# name in this map. Used primarily for the "Taste of Nitonia (Free)"
# Production Suite, which repackages content from multiple templates and
# doesn't carry genre info in its own folder name.

TEMPLATE_NAME_TO_GENRE: dict[str, str] = {
    # Tech house / progressive
    "Telefunk":       "tech_house",
    # Disco / dance
    "Disco Trouble":  "disco_house",
    "Stardust":       "dance_pop",
    # Future Rave / Big Room EDM
    "Andromeda":      "future_rave_mainstage",
    "Mystery":        "big_room_edm",
    "New Age":        "big_room_edm",
    "Tiger":          "big_room_edm",
    # LoFi
    "Creamy":         "lo-fi_hip_hop",
    "Dark Chocolate": "lo-fi_hip_hop",
    "Lemon Drop":     "lo-fi_hip_hop",
    "Moonscape":      "lo-fi_hip_hop",
    "Sunshine":       "lo-fi_hip_hop",
    # Synthwave
    "Activate":       "synthwave",
    "Game":           "synthwave",
    "Neon":           "synthwave",
    "Quest":          "synthwave",
    "Zodiac":         "synthwave",
    # Production Suite names — used as fallback for "Taste of Nitonia"
    # samples that repackage content from named suites. These mirror
    # NITONIA_SUITE_TO_TAG but match on substring rather than exact folder.
    "Addictive":      "tech_house",
    "LoFi Latte":     "lo-fi_hip_hop",
    "Retroactive":    "synthwave",
    "Stadion":        "big_room_edm",
    "Underworld":     "techno",
}


def template_name_to_genre(template_name: str | None) -> str | None:
    """Map a Nitonia template name (case-insensitive) to its primary genre,
    or None when no mapping exists."""
    if not template_name:
        return None
    norm = template_name.strip()
    for known, genre in TEMPLATE_NAME_TO_GENRE.items():
        if known.lower() == norm.lower():
            return genre
    return None


def template_genre_in_path(path: str) -> str | None:
    """Scan an entire file path (case-insensitive substring match) for any
    known template name. Returns the first matching genre, or None.

    Used by the indexer as a last-resort fallback when filename bracket and
    Production Suite lookups both fail — common for "Taste of Nitonia (Free)"
    samples that contain repackaged content from other templates."""
    path_lower = path.lower()
    for template_name, genre in TEMPLATE_NAME_TO_GENRE.items():
        if template_name.lower() in path_lower:
            return genre
    return None


def compatible_genres(primary_genre: str) -> list[str]:
    """Return the ordered compatibility list for a primary genre. If the
    genre isn't in the matrix, returns [primary_genre] alone."""
    return COMPATIBILITY_MATRIX.get(primary_genre, [primary_genre])


def compatibility_distance(from_genre: str, to_genre: str) -> int:
    """How far apart are two genres? 0 = same genre, higher = more distant.
    Returns a large number if `to_genre` isn't in `from_genre`'s compatibility
    list — the query layer treats that as "no match, exclude"."""
    chain = compatible_genres(from_genre)
    try:
        return chain.index(to_genre)
    except ValueError:
        return 999
