"""Query interface over the per-genre pattern JSON files in knowledge_base/.

Loads each pattern file lazily on first request and caches in memory. The
knowledge base is read-only at runtime (~511 KB total), so an in-memory
cache is appropriate and gives consistent fast queries.

Genre fallback: when a query targets a low_sample genre, callers can opt
in to fallback via get_fallback_genre() which returns the closest non-
low-sample compatible genre.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Optional

from extraction.genre_compatibility import compatible_genres


logger = logging.getLogger(__name__)

_REPO_ROOT       = Path(__file__).resolve().parent.parent
_DEFAULT_KB_ROOT = _REPO_ROOT / "knowledge_base"


# All per-genre pattern file names we know how to query
_PATTERN_FILES = {
    "harmonic_motion",
    "structural_template",
    "rhythmic_profile",
    "melodic_contour",
    "melodic_contour_intervals",
    "production_pattern",
    "voice_leading",
    "transition_pattern",
}


class KnowledgeBaseQuery:
    """Lazy-loading query layer over knowledge_base/patterns/by_genre/{genre}/*.json."""

    def __init__(self, knowledge_base_path: Path = _DEFAULT_KB_ROOT):
        self.root = Path(knowledge_base_path)
        self._manifest:    dict        = self._load_manifest()
        self._pattern_cache: dict[tuple[str, str], Optional[dict]] = {}
        self.low_sample_genres: set[str] = set(self._manifest.get("low_sample_genres", []))
        self.known_genres:      set[str] = set(self._manifest.get("genres", []))

    # ── Manifest + raw file loading ─────────────────────────────────────

    def _load_manifest(self) -> dict:
        path = self.root / "patterns" / "_manifest.json"
        if not path.exists():
            logger.warning("knowledge_base manifest missing at %s", path)
            return {}
        return json.loads(path.read_text())

    def _load_pattern_file(self, genre: str, pattern_type: str) -> Optional[dict]:
        key = (genre, pattern_type)
        if key in self._pattern_cache:
            return self._pattern_cache[key]
        if pattern_type not in _PATTERN_FILES:
            raise ValueError(f"unknown pattern_type {pattern_type!r}")
        path = self.root / "patterns" / "by_genre" / genre / f"{pattern_type}.json"
        if not path.exists():
            self._pattern_cache[key] = None
            return None
        try:
            data = json.loads(path.read_text())
        except json.JSONDecodeError as exc:
            logger.warning("Could not parse %s: %s", path, exc)
            data = None
        self._pattern_cache[key] = data
        return data

    # ── Public query methods ────────────────────────────────────────────

    def is_low_sample(self, genre: str) -> bool:
        """True when the genre's per-genre sample count is below the
        manifest's low_sample threshold (default N<3)."""
        return genre in self.low_sample_genres

    def get_fallback_genre(self, genre: str) -> Optional[str]:
        """Return the closest non-low-sample compatible genre, or None if
        none of the compatible genres meet the bar. Caller decides whether
        to query the fallback or stick with the primary."""
        for candidate in compatible_genres(genre):
            if candidate == genre:
                continue
            if candidate in self.known_genres and not self.is_low_sample(candidate):
                return candidate
        return None

    def get_genre_signature(self, genre: str) -> dict:
        """Compact summary of a genre — BPM range, top progression, modal
        color, sample count. Useful for quick logging and human inspection.
        Returns {} when genre has no data."""
        hm    = self._load_pattern_file(genre, "harmonic_motion") or {}
        struct = self._load_pattern_file(genre, "structural_template") or {}
        rprof = self._load_pattern_file(genre, "rhythmic_profile") or {}

        top_progression = None
        if hm.get("common_progressions"):
            top_progression = hm["common_progressions"][0].get("pattern")

        modal = None
        if hm.get("modal_color_distribution"):
            modal = max(hm["modal_color_distribution"].items(),
                        key=lambda kv: kv[1])[0]

        bpm_p50 = (rprof.get("bpm_norm") or {}).get("p50")

        return {
            "genre":           genre,
            "sample_count":    hm.get("sample_count") or struct.get("sample_count") or 0,
            "low_sample":      self.is_low_sample(genre),
            "top_progression": top_progression,
            "modal_color":     modal,
            "bpm_p50":         bpm_p50,
            "common_keys":     (hm.get("key_distribution") or {}).get("common_keys", []),
            "minor_keys_pct":  (hm.get("key_distribution") or {}).get("minor_keys_pct"),
        }

    def get_common_progressions(self, genre: str, section: Optional[str] = None,
                                min_frequency: float = 0.1) -> list[dict]:
        """Progressions with frequency >= `min_frequency`. When `section` is
        provided, returns progressions where `section` appears in
        typical_sections."""
        hm = self._load_pattern_file(genre, "harmonic_motion")
        if not hm:
            return []
        out = []
        for p in hm.get("common_progressions", []):
            if p.get("frequency", 0.0) < min_frequency:
                continue
            if section and section not in (p.get("typical_sections") or []):
                continue
            out.append(p)
        return out

    def get_rhythmic_profile(self, genre: str, element: str = "bass") -> Optional[dict]:
        """Per-element rhythmic profile (kick, snare, hat_closed, hat_open,
        ride, bass, sub_bass). Returns the full profile dict for that
        element, or None when the element isn't recorded for this genre."""
        rprof = self._load_pattern_file(genre, "rhythmic_profile")
        if not rprof:
            return None
        per_element = rprof.get("per_element") or {}
        return per_element.get(element)

    def get_voice_leading_patterns(self, genre: str,
                                    min_frequency: float = 0.05) -> list[dict]:
        """Voice-leading transitions with frequency >= `min_frequency`."""
        vl = self._load_pattern_file(genre, "voice_leading")
        if not vl:
            return []
        return [t for t in vl.get("common_transitions", [])
                if t.get("frequency", 0.0) >= min_frequency]

    def get_melodic_contour_patterns(self, genre: str) -> list[dict]:
        """Top melodic contour shapes for the genre, with typical_sections."""
        mc = self._load_pattern_file(genre, "melodic_contour")
        if not mc:
            return []
        return list(mc.get("common_shapes") or [])

    def get_structural_template(self, genre: str) -> Optional[dict]:
        """Full structural_template payload for the genre, or None."""
        return self._load_pattern_file(genre, "structural_template")

    def get_transition_patterns(self, genre: str,
                                  section_pair: Optional[str] = None) -> dict:
        """Returns by_section_pair keyed dict, optionally filtered to one
        "from->to" pair."""
        tp = self._load_pattern_file(genre, "transition_pattern")
        if not tp:
            return {}
        by_pair = tp.get("by_section_pair") or {}
        if section_pair:
            return {section_pair: by_pair.get(section_pair)} if section_pair in by_pair else {}
        return by_pair

    def get_production_pattern(self, genre: str) -> Optional[dict]:
        """Full production_pattern payload (track counts, plugin chains,
        master_limiter_pct, etc.). Available only for genres with ALS file
        contributions — community-MIDI-only genres return None."""
        return self._load_pattern_file(genre, "production_pattern")
