"""Generation context — the bundle of inputs a generator needs to produce
asset variations.

Validation runs at construction time against the actual knowledge_base
manifest, so a generator can never be invoked with a genre that isn't in
the data. This catches roadmap-card / API plumbing bugs early.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

from generators.output_modes import OutputMode


# ── Constants loaded from the knowledge base at import time ─────────────────

_REPO_ROOT      = Path(__file__).resolve().parent.parent
_DEFAULT_KB     = _REPO_ROOT / "knowledge_base"
_MANIFEST_PATH  = _DEFAULT_KB / "patterns" / "_manifest.json"

KNOWN_SECTIONS: set[str] = {
    "intro", "verse", "build", "drop", "breakdown", "sparse",
    "outro", "main_drop", "general",
}

# Roles a generator can be invoked with. Open-set — Phase 2A.1 adds
# chord_reharmonizer / bass_line / melody_alternative; future phases add more.
# We validate only the format of the role string, not the value.
_ROLE_RE = re.compile(r"^[a-z][a-z0-9_]+$")


@lru_cache(maxsize=1)
def _load_known_genres(manifest_path: Path = _MANIFEST_PATH) -> frozenset[str]:
    """Read the knowledge_base manifest and return its list of genres.
    Cached because the manifest is read-only at runtime."""
    if not manifest_path.exists():
        # Tests or development without a knowledge_base/ — return empty set
        # rather than failing import. GenerationContext.__post_init__ then
        # accepts any genre (and tests can patch this).
        return frozenset()
    data = json.loads(manifest_path.read_text())
    return frozenset(data.get("genres", []))


# Module-level alias so consumers can do `from generators import KNOWN_GENRES`
KNOWN_GENRES: frozenset[str] = _load_known_genres()


# ── Key string validator ────────────────────────────────────────────────────

# Matches:
#   "G minor", "C major", "F# minor", "Bb major"
#   "Gm", "Cmaj", "F#m"   (compact form)
#   "G"                    (key letter only — major assumed)
_KEY_RE = re.compile(
    r"^(?P<letter>[A-G])(?P<accidental>[#b]?)\s*"
    r"(?P<mode>minor|major|min|maj|m)?$",
    re.IGNORECASE,
)


def _validate_key(s: str) -> bool:
    """Return True if `s` parses as a musical key."""
    return bool(_KEY_RE.match((s or "").strip()))


# ── Dataclass ───────────────────────────────────────────────────────────────

@dataclass
class GenerationContext:
    """Inputs for a generator call. Validation runs in __post_init__.

    Args:
      user_key: e.g. "G minor". Required.
      user_bpm: integer BPM. Required.
      detected_genre: must be a member of KNOWN_GENRES (loaded from
        knowledge_base/patterns/_manifest.json at module import time).
      section: must be in KNOWN_SECTIONS.
      source_patterns: free-form dict carrying analyzer output relevant to
        the generation (e.g. existing chord progression, melody contour).
      target_role: snake_case role identifier (e.g. "chord_reharmonizer").
      variation_count: how many variations to produce (1–10).
      output_modes: list of OutputMode the caller wants back. Phase 2A.1
        honors only [OutputMode.MIDI]; others raise NotImplementedYetError
        when the generator dispatches to the output writer.
    """
    user_key:         str
    user_bpm:         int
    detected_genre:   str
    section:          str
    source_patterns:  dict[str, Any] = field(default_factory=dict)
    target_role:      str            = "unknown"
    variation_count:  int            = 3
    output_modes:     list[OutputMode] = field(default_factory=lambda: [OutputMode.MIDI])

    def __post_init__(self) -> None:
        # detected_genre must be a known bucket — strict only when the
        # knowledge base is available (allow empty KNOWN_GENRES for tests).
        if KNOWN_GENRES and self.detected_genre not in KNOWN_GENRES:
            raise ValueError(
                f"detected_genre={self.detected_genre!r} is not a known genre. "
                f"Expected one of {sorted(KNOWN_GENRES)}."
            )

        if not _validate_key(self.user_key):
            raise ValueError(
                f"user_key={self.user_key!r} doesn't parse as a musical key. "
                f"Expected forms like 'G minor', 'C major', 'F#m', 'Bb'."
            )

        if not isinstance(self.user_bpm, int):
            raise TypeError(f"user_bpm must be int, got {type(self.user_bpm).__name__}")
        if not (40 <= self.user_bpm <= 220):
            raise ValueError(f"user_bpm={self.user_bpm} outside [40, 220]")

        if self.section not in KNOWN_SECTIONS:
            raise ValueError(
                f"section={self.section!r} not in {sorted(KNOWN_SECTIONS)}"
            )

        if not _ROLE_RE.match(self.target_role):
            raise ValueError(
                f"target_role={self.target_role!r} must be snake_case "
                f"(matching [a-z][a-z0-9_]+)"
            )

        if not isinstance(self.variation_count, int):
            raise TypeError(
                f"variation_count must be int, got {type(self.variation_count).__name__}"
            )
        if not (1 <= self.variation_count <= 10):
            raise ValueError(f"variation_count={self.variation_count} outside [1, 10]")

        if not self.output_modes:
            raise ValueError("output_modes cannot be empty")
        # Normalize: accept string values like "midi" by coercing to OutputMode
        normalized: list[OutputMode] = []
        for m in self.output_modes:
            if isinstance(m, OutputMode):
                normalized.append(m)
                continue
            try:
                normalized.append(OutputMode(m))
            except ValueError:
                raise ValueError(
                    f"output_mode {m!r} is not a valid OutputMode. "
                    f"Expected one of {[o.value for o in OutputMode]}."
                )
        self.output_modes = normalized
