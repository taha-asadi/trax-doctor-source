"""User-patterns builder — Phase 2A.2.

Converts a parsed `ProjectData` (plus the supplementary analysis the
existing pipeline already computes — harmonic_journey, sections, etc.)
into the flat `user_patterns` dict consumed by ReferenceComparison.

The shape is intentionally permissive: any missing field is simply
absent in the dict, and the comparison engine skips dimensions it can't
populate. So if a track has no bass, the bass_syncopation dimension is
omitted — not crashed.
"""

from __future__ import annotations

import logging
from typing import Optional

from als_parser import ProjectData, TrackInfo


logger = logging.getLogger(__name__)


def build_user_patterns(data: ProjectData,
                          harmonic_journey: Optional[dict] = None,
                          ) -> dict:
    """Construct the user_patterns dict that ReferenceComparison consumes.

    Args:
      data: parsed ProjectData (existing pipeline output)
      harmonic_journey: precomputed harmonic_journey dict (from
        als_parser.analyze_harmonic_journey). Optional; passing it
        avoids recomputing.
    """
    harmonic = _build_harmonic(data, harmonic_journey)
    rhythmic = _build_rhythmic(data)
    structural = _build_structural(data, harmonic_journey)
    voice_leading = _build_voice_leading(data)
    production = _build_production(data)

    return {
        "harmonic":      harmonic,
        "rhythmic":      rhythmic,
        "structural":    structural,
        "voice_leading": voice_leading,
        "production":    production,
    }


# ── Harmonic ───────────────────────────────────────────────────────────────

def _build_harmonic(data: ProjectData,
                      harmonic_journey: Optional[dict]) -> dict:
    """Extract harmonic metrics: unique chord count + harmonic stagnation."""
    out: dict = {}
    if harmonic_journey:
        if "unique_chords" in harmonic_journey:
            out["unique_chords"] = harmonic_journey["unique_chords"]
        # harmonic_stagnation: fraction of bars dominated by a single chord.
        # If section_chords lists per-section dominants, the stagnation pct
        # is 1 - (distinct_section_chords / total_sections).
        sc = harmonic_journey.get("section_chords") or []
        if isinstance(sc, list) and sc:
            chords = [s.get("chord") for s in sc if isinstance(s, dict) and s.get("chord")]
            if chords:
                from collections import Counter
                counts = Counter(chords)
                most_common_n = counts.most_common(1)[0][1]
                out["harmonic_stagnation"] = round(most_common_n / len(chords), 3)
    return out


# ── Rhythmic ───────────────────────────────────────────────────────────────

def _build_rhythmic(data: ProjectData) -> dict:
    """Extract bass/kick density + syncopation; tempo."""
    out: dict = {"bpm": getattr(data, "bpm", None)}
    bass = _first_track_by_category(data.tracks, ("bass",))
    kick = _first_track_by_category(data.tracks, ("drums",), name_filter=("kick",))
    if bass and bass.pattern:
        out["bass_syncopation"]    = round(bass.pattern.syncopation_score, 3)
        out["bass_notes_per_bar"]  = bass.pattern.notes_per_bar
    if kick and kick.pattern:
        out["kick_syncopation"]    = round(kick.pattern.syncopation_score, 3)
        out["kick_notes_per_bar"]  = kick.pattern.notes_per_bar
    return {k: v for k, v in out.items() if v is not None}


def _first_track_by_category(tracks: list[TrackInfo],
                                categories: tuple[str, ...],
                                name_filter: Optional[tuple[str, ...]] = None,
                                ) -> Optional[TrackInfo]:
    """Return the first non-muted track matching `categories`. When
    `name_filter` is set, the track's name (lowercased) must also contain
    one of those substrings — used for picking the kick out of the drum
    category."""
    for t in tracks:
        if t.is_muted:
            continue
        if t.category not in categories:
            continue
        if name_filter:
            n = (t.name or "").lower()
            if not any(s in n for s in name_filter):
                continue
        return t
    return None


# ── Structural ─────────────────────────────────────────────────────────────

def _build_structural(data: ProjectData,
                        harmonic_journey: Optional[dict] = None) -> dict:
    # ProjectData carries arrangement_length_bars (als_parser.py:218);
    # the prior "arrangement_bars" attr name was wrong and the lookup
    # silently returned None, skipping the total_bars dimension.
    # Sections aren't preserved on ProjectData — _detect_sections feeds
    # analyze_harmonic_journey at parse time and the result lives inside
    # the journey dict's section_chords list. We use its length as
    # section_count.
    out: dict = {}
    if harmonic_journey:
        section_chords = harmonic_journey.get("section_chords")
        if isinstance(section_chords, list) and section_chords:
            out["section_count"] = len(section_chords)
    total_bars = getattr(data, "arrangement_length_bars", None)
    if total_bars:
        out["total_bars"] = total_bars
    return out


# ── Voice leading ──────────────────────────────────────────────────────────

def _build_voice_leading(data: ProjectData) -> dict:
    """Voice leading isn't routinely extracted by the existing pipeline,
    so we emit an empty dict; downstream the engine will just skip these
    dimensions when the field is missing. This is the right behavior:
    when we add voice-leading extraction in a future phase, the engine
    starts producing comparisons automatically."""
    return {}


# ── Production ─────────────────────────────────────────────────────────────

def _build_production(data: ProjectData) -> dict:
    out: dict = {}
    tracks = data.tracks or []
    audible = [t for t in tracks if not t.is_muted and t.category not in ("return", "group")]
    if audible:
        out["track_count"]          = len(audible)
        out["eq_coverage"]          = sum(1 for t in audible if t.has_eq)
        out["compression_coverage"] = sum(1 for t in audible if t.has_compressor)
    return out


__all__ = ["build_user_patterns"]
