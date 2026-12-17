"""Query interface over the Nitonia INDEX.json.

Loads the index at construction (1.2 MB JSON read; sub-second). All queries
operate against in-memory dicts.

Cross-genre fallback: when the primary genre returns no results, the query
expands to compatible_genres (in compatibility-distance order) until at
least one asset matches. The closer the fallback genre, the higher its
rank — so the caller naturally gets the most-relevant alternative first.

Ranking: when multiple assets match, they're sorted by:
  primary-genre match > compatible-genre by distance
  exact key match > no key match
  exact BPM match > narrow tempo_flexibility within ±4 BPM > wide
  character-tag overlap adds bonus
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Optional

from extraction.genre_compatibility import compatibility_distance


logger = logging.getLogger(__name__)

_DEFAULT_INDEX = Path(
    os.path.expanduser("~/trax-knowledge-source/nitonia-library/INDEX.json")
)


class NitoniaQuery:
    """Read-only query layer over INDEX.json."""

    def __init__(self, index_path: Path = _DEFAULT_INDEX):
        self.index_path = Path(index_path)
        if not self.index_path.exists():
            raise FileNotFoundError(
                f"Nitonia INDEX.json not found at {self.index_path}. "
                f"Run: python -m extraction.run_nitonia_index"
            )
        self._index = json.loads(self.index_path.read_text())
        self.library_root = Path(self._index.get("source_root", self.index_path.parent))

    # ── Public lookup methods ───────────────────────────────────────────

    def find_samples(self, category: str, primary_genre: str, *,
                     allow_cross_genre: bool = True, character: Optional[list[str]] = None,
                     key: Optional[str] = None, bpm: Optional[int] = None,
                     limit: int = 20) -> list[dict]:
        """Find samples in the index matching the given filters, ranked
        by relevance. Returns up to `limit` assets with absolute_path
        added for caller convenience."""
        return self._query(
            self._index.get("samples", []),
            category=category, primary_genre=primary_genre,
            allow_cross_genre=allow_cross_genre,
            character=character, key=key, bpm=bpm, limit=limit,
        )

    def find_presets(self, category: str, primary_genre: str, *,
                     allow_cross_genre: bool = True,
                     character: Optional[list[str]] = None,
                     limit: int = 20) -> list[dict]:
        """Find Serum presets (.fxp). Presets don't carry key/BPM in v1."""
        return self._query(
            self._index.get("presets", []),
            category=category, primary_genre=primary_genre,
            allow_cross_genre=allow_cross_genre,
            character=character, key=None, bpm=None, limit=limit,
        )

    def find_midi_files(self, category: str, primary_genre: str, *,
                        allow_cross_genre: bool = True,
                        key: Optional[str] = None, bpm: Optional[int] = None,
                        limit: int = 20) -> list[dict]:
        """Find MIDI files (.mid) — useful as harmonic/rhythmic seeds for
        the chord/bass/melody generators."""
        return self._query(
            self._index.get("midi_files", []),
            category=category, primary_genre=primary_genre,
            allow_cross_genre=allow_cross_genre,
            character=None, key=key, bpm=bpm, limit=limit,
        )

    def find_template(self, primary_genre: str, *,
                      allow_cross_genre: bool = True,
                      key: Optional[str] = None, bpm: Optional[int] = None) -> Optional[dict]:
        """Find a single .als template that best matches genre/key/BPM.
        Used by future Ableton-output mode (Remix) — returns the top-
        ranked match or None."""
        ranked = self._query(
            self._index.get("ableton_projects", []),
            category="template.full_song", primary_genre=primary_genre,
            allow_cross_genre=allow_cross_genre,
            character=None, key=key, bpm=bpm, limit=1,
        )
        return ranked[0] if ranked else None

    # ── Core query + ranking ────────────────────────────────────────────

    def _query(self, collection: list[dict], *,
               category: str, primary_genre: str, allow_cross_genre: bool,
               character: Optional[list[str]], key: Optional[str],
               bpm: Optional[int], limit: int) -> list[dict]:
        # Filter by category exactly. The category taxonomy is dotted so we
        # support prefix match too: passing "drums" matches drums.kick + etc.
        def category_match(asset_cat: str) -> bool:
            if asset_cat == category:
                return True
            if "." not in category and asset_cat.startswith(category + "."):
                return True
            return False

        candidates = [a for a in collection if category_match(a.get("category", ""))]
        if not candidates:
            return []

        # Score each candidate. Negative score → drop the asset entirely
        # (genre incompatible).
        scored: list[tuple[int, dict]] = []
        for a in candidates:
            score = self._score(a, primary_genre=primary_genre,
                                allow_cross_genre=allow_cross_genre,
                                key=key, bpm=bpm, character=character)
            if score < 0:
                continue
            scored.append((score, a))

        if not scored:
            return []

        # Sort descending by score
        scored.sort(key=lambda t: -t[0])
        out = []
        for _, a in scored[:limit]:
            # Surface absolute path for caller convenience without mutating
            # the cached index dict
            enriched = dict(a)
            enriched["absolute_path"] = str(self.library_root / a["path"])
            out.append(enriched)
        return out

    def _score(self, asset: dict, *, primary_genre: str, allow_cross_genre: bool,
               key: Optional[str], bpm: Optional[int],
               character: Optional[list[str]]) -> int:
        """Higher score = better match. Returns -1 to exclude.

        Scoring buckets:
          genre: 0–100  (100 = exact, less for compatible, -1 = incompatible)
          key:   0–20
          bpm:   0–20
          char:  0–N    (5 per matching tag)
        """
        score = 0

        # Genre proximity
        asset_genre = asset.get("primary_genre")
        if asset_genre == primary_genre:
            score += 100
        elif allow_cross_genre and asset_genre:
            dist = compatibility_distance(primary_genre, asset_genre)
            if dist >= 999:
                return -1
            score += max(0, 100 - dist * 25)
        else:
            return -1

        # Key match (exact)
        if key:
            asset_key = asset.get("key")
            if asset_key:
                # Loose match: same letter + same mode → 20pts
                # exact string match → 25pts (different spelling like "Bb" vs "A#")
                if asset_key == key:
                    score += 25
                elif self._keys_equivalent(asset_key, key):
                    score += 20
                # else no bonus

        # BPM proximity
        if bpm:
            asset_bpm = asset.get("bpm")
            tempo_flex = asset.get("tempo_flexibility")
            if asset_bpm:
                delta = abs(int(asset_bpm) - bpm)
                if delta == 0:
                    score += 20
                elif delta <= 4 and tempo_flex in ("narrow", "medium"):
                    score += 10
                elif delta <= 10 and tempo_flex == "medium":
                    score += 5
                elif delta <= 20 and tempo_flex == "wide":
                    score += 3
            elif tempo_flex == "wide":
                # One-shot: tempo-agnostic, treat as small positive
                score += 5

        # Character match
        if character:
            tags = set(asset.get("character_tags") or [])
            overlap = sum(1 for c in character if c in tags)
            score += overlap * 5

        return score

    # Best-effort enharmonic equivalence — used so "Bb" and "A#" rank equally
    @staticmethod
    def _keys_equivalent(a: str, b: str) -> bool:
        eq = {
            "Db": "C#", "Eb": "D#", "Gb": "F#", "Ab": "G#", "Bb": "A#",
            "C#": "Db", "D#": "Eb", "F#": "Gb", "G#": "Ab", "A#": "Bb",
        }
        def norm(k: str) -> str:
            s = (k or "").strip()
            # Strip mode suffix for comparison
            for suffix in (" minor", " major", "min", "maj", "m"):
                if s.lower().endswith(suffix):
                    s = s[:-len(suffix)].strip()
                    break
            return s
        na, nb = norm(a), norm(b)
        return na == nb or eq.get(na) == nb or eq.get(nb) == na

    # ── Inspection helpers (useful for tests + smoke) ──────────────────

    def totals(self) -> dict:
        """Return the totals block from the loaded INDEX.json."""
        return dict(self._index.get("totals", {}))

    def categories_present(self, asset_type: str = "samples") -> set[str]:
        """Set of all category labels for a given asset_type
        (samples / presets / midi_files / ableton_projects)."""
        return {a.get("category") for a in self._index.get(asset_type, [])
                if a.get("category")}

    def genres_present(self, asset_type: str = "samples") -> set[str]:
        return {a.get("primary_genre") for a in self._index.get(asset_type, [])
                if a.get("primary_genre")}
