"""Nitonia library indexer — Phase 2A.1.0.

Walks ~/trax-knowledge-source/nitonia-library/ and produces INDEX.json
covering samples (.wav), presets (.fxp), MIDI files (.mid), and Ableton
projects (.als). The index is consumed at runtime by NitoniaQuery to
locate assets for the MIDI generators.

Skip rules:
  - `Samples/` subfolders: these are .als-project-internal copies of kit
    samples. They duplicate Production Suite kit content and sometimes
    contain track-specific stems that aren't library content. Skip.
  - `Backup/`, `Backups/`, `Project Backups/`: Ableton autosaves.
  - `.asd` files: Ableton sample-analysis cache, not audio.

Dedupe: assets with the same basename appearing in multiple Production
Suites or Templates get deduped — Production Suites paths preferred.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import wave
from collections import Counter
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional

from extraction.category_taxonomy import classify
from extraction.genre_compatibility import compatible_genres, template_genre_in_path
from extraction.metadata_extractor import (
    NITONIA_BRACKET_TO_TAG, NITONIA_SUITE_TO_TAG,
)


logger = logging.getLogger(__name__)


# ── Library layout ──────────────────────────────────────────────────────────

NITONIA_ROOT = Path("./local-inputs/nitonia-library")
DEFAULT_OUTPUT = NITONIA_ROOT / "INDEX.json"
INDEX_VERSION = "0.3.0"

# Subfolder names we skip entirely during the walk
_SKIP_DIR_NAMES = {"backup", "backups", "project backups", "samples"}


# ── Filename parsing helpers ────────────────────────────────────────────────

# Match the "[Nitonia - Template Name]" or "(Nitonia-Template)" suffix in FXP/WAV
# filenames. Captures the template name with whitespace stripped.
_TEMPLATE_SUFFIX_RE = re.compile(
    r"[\[\(]\s*nitonia\s*[-–]?\s*(?P<template>[^\]\)]+?)\s*[\]\)]",
    re.IGNORECASE,
)

# Key + BPM in filenames. The key part is flexible: A-G with optional #/b and
# optional minor/major suffix. BPM is 2-3 digits possibly followed by "bpm".
_KEY_IN_NAME_RE = re.compile(
    r"\b(?P<key>[A-G][#b]?(?:min|maj|m)?)\s*(?P<bpm>\d{2,3})\s*bpm\b",
    re.IGNORECASE,
)
_KEY_BARE_RE = re.compile(
    r"\b(?P<key>[A-G][#b]?)(?P<mode>min|maj|m)?\b(?!\w)",
)
_BPM_BARE_RE = re.compile(r"\b(?P<bpm>\d{2,3})\s*bpm\b", re.IGNORECASE)


# Filename-derived character tags. v1: word-spotting only.
_CHARACTER_WORDS = {
    "punchy", "deep", "warm", "bright", "dark", "soft", "hard", "vintage",
    "analog", "tight", "wide", "lush", "dry", "wet", "fat", "thin",
    "clean", "dirty", "saturated", "mellow", "edgy", "smooth", "crunchy",
}

# Kit-name → character hints (when a sample sits inside a named kit folder).
_KIT_CHARACTER_HINTS = {
    "coffee":    ["warm", "smooth"],
    "splash":    ["bright", "wet"],
    "nicotine":  ["dark", "edgy"],
    "sugar":     ["bright", "sweet"],
    "dance":     ["punchy", "energetic"],
    "medicine":  ["clean", "tight"],
    "rave":      ["hard", "edgy"],
    "flavor":    ["warm"],
    "whiplash":  ["hard", "punchy"],
    "creamy":    ["smooth", "warm"],
    "lemon drop":["bright", "mellow"],
    "moonscape": ["dark", "atmospheric"],
    "sunshine":  ["bright", "warm"],
    "dark chocolate": ["dark", "warm"],
}

# Suite/Template folder → character hints
_SUITE_CHARACTER_HINTS = {
    "Retroactive":   ["vintage", "analog", "synthwave"],
    "LoFi Latte":    ["lo-fi", "vintage", "mellow"],
    "Stadion":       ["punchy", "wide"],
    "Underworld":    ["dark", "hard"],
    "Addictive":     ["punchy", "tight"],
}


# ── Dataclasses for the index ───────────────────────────────────────────────

@dataclass
class Asset:
    id:                 str
    path:               str
    filename:           str
    category:           str
    production_suite:   Optional[str]
    template_name:      Optional[str]
    primary_genre:      Optional[str]
    compatible_genres:  list[str]    = field(default_factory=list)
    character_tags:     list[str]    = field(default_factory=list)
    key:                Optional[str] = None
    bpm:                Optional[int] = None
    tempo_flexibility:  Optional[str] = None
    duration_sec:       Optional[float] = None
    format:             str           = ""


@dataclass
class IndexTotals:
    samples:           int = 0
    presets:           int = 0
    midi_files:        int = 0
    ableton_projects:  int = 0


# ── Path → metadata derivation ──────────────────────────────────────────────

def _file_id(abs_path: Path) -> str:
    return hashlib.sha1(str(abs_path.resolve()).encode("utf-8")).hexdigest()[:12]


def _walk_assets(extension: str, root: Path) -> list[Path]:
    """Recursive walk that skips backup-style + samples subfolders."""
    out: list[Path] = []
    ext_lower = extension.lower()
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d.lower() not in _SKIP_DIR_NAMES]
        for f in filenames:
            if f.lower().endswith(ext_lower):
                out.append(Path(dirpath) / f)
    out.sort()
    return out


def _dedupe_by_basename(paths: list[Path]) -> list[Path]:
    """Same basename appearing in multiple library locations = one asset.
    Prefer paths under `Production Suites/` over `Templates/` (the suite is
    the primary packaging — Templates are repackaged individual templates)."""
    seen: dict[str, Path] = {}
    for p in paths:
        name = p.name
        if name not in seen:
            seen[name] = p
            continue
        # Prefer Production Suites path
        cur_is_suite = "Production Suites" in seen[name].parts
        new_is_suite = "Production Suites" in p.parts
        if new_is_suite and not cur_is_suite:
            seen[name] = p
    return sorted(seen.values())


def _derive_production_suite(rel_parts: tuple[str, ...]) -> Optional[str]:
    """Production Suites/NITONIA - X (Genre) [Production Suite]/... → 'X'.
    Returns None when the path doesn't live under a Production Suite."""
    if not rel_parts or rel_parts[0] != "Production Suites" or len(rel_parts) < 2:
        return None
    full = rel_parts[1]
    m = re.match(r"NITONIA\s*-\s*(?P<name>.+?)\s*\(", full, re.IGNORECASE)
    return m.group("name").strip() if m else None


def _derive_template_name(filename: str, rel_parts: tuple[str, ...]) -> Optional[str]:
    """Pull a template name from:
       1. Filename suffix "[Nitonia - Template Name]"  ← strongest signal
       2. Folder path "Templates/NITONIA - Template Name (Genre) [Template]/"
       3. Folder name "... - Template Name - ..." anywhere in path
    """
    m = _TEMPLATE_SUFFIX_RE.search(filename)
    if m:
        return m.group("template").strip()

    if rel_parts and rel_parts[0] == "Templates" and len(rel_parts) > 1:
        m = re.match(r"NITONIA\s*-\s*(?P<name>.+?)\s*\(", rel_parts[1], re.IGNORECASE)
        if m:
            return m.group("name").strip()

    # Fallback: scan path components for a "NITONIA - Name [Template]" segment
    for part in rel_parts:
        m = re.search(r"NITONIA\s*-\s*(?P<name>[^-\[\(]+?)\s+\d{2,3}\s*bpm", part, re.IGNORECASE)
        if m:
            return m.group("name").strip().title()
    return None


def _derive_genre(filename: str, rel_parts: tuple[str, ...]) -> Optional[str]:
    """Genre derivation priority:
       1. Filename bracket suffix "[Big Room EDM Template]" → look up in BRACKET_TO_TAG
       2. Path component "[Big Room EDM Template]" → same
       3. Path component matches a Production Suite name → SUITE_TO_TAG
       4. Template-name fallback: scan path for known template name
          (recovers "Taste of Nitonia" repackaged content)
       5. None
    """
    full_path = "/".join(rel_parts)

    # 1 + 2: any "[X Template]" bracket anywhere in the path
    m = re.search(r"\[([^\]]+?Template)\]", full_path)
    if m:
        bracket = m.group(1).strip()
        if bracket in NITONIA_BRACKET_TO_TAG:
            return NITONIA_BRACKET_TO_TAG[bracket]

    # 3: Production Suite folder name match
    if rel_parts and rel_parts[0] == "Production Suites" and len(rel_parts) > 1:
        suite_folder = rel_parts[1]
        if suite_folder in NITONIA_SUITE_TO_TAG:
            return NITONIA_SUITE_TO_TAG[suite_folder]

    # 4: Template-name fallback — Taste of Nitonia repackaged content lives
    # under "Production Suites/NITONIA - Taste of Nitonia (Free) [...]/" but
    # contains samples from other templates (Disco Trouble, Telefunk, etc).
    # Scan the path for any known template name and use its mapped genre.
    return template_genre_in_path(full_path)


def _extract_key_bpm(haystack: str) -> tuple[Optional[str], Optional[int]]:
    """Pull (key, bpm) from a filename or folder name."""
    key: Optional[str] = None
    bpm: Optional[int] = None

    m = _KEY_IN_NAME_RE.search(haystack)
    if m:
        raw_key = m.group("key")
        try:
            bpm = int(m.group("bpm"))
        except ValueError:
            pass
        key = _normalize_key(raw_key)
        return key, bpm

    m = _BPM_BARE_RE.search(haystack)
    if m:
        try:
            bpm = int(m.group("bpm"))
        except ValueError:
            pass

    # Find a bare key like "Cm" or "F#min" or "Amaj" — only if it's adjacent
    # to a BPM marker or sits on its own token to avoid false positives like
    # "A" inside other words.
    for token in re.finditer(r"\b([A-G][#b]?)(min|maj|m)?\b", haystack):
        chunk = token.group(0)
        # Require either an explicit mode suffix or context like " 120 BPM"
        if token.group(2) is not None:
            key = _normalize_key(chunk)
            break
    return key, bpm


def _normalize_key(raw: str) -> str:
    """'Cm' → 'C minor', 'Amaj' → 'A major', 'F#' → 'F#'."""
    raw = raw.strip()
    m = re.match(r"([A-G][#b]?)(min|maj|m)?$", raw, re.IGNORECASE)
    if not m:
        return raw
    letter = m.group(1)
    mode = (m.group(2) or "").lower()
    if mode == "min" or mode == "m":
        return f"{letter} minor"
    if mode == "maj":
        return f"{letter} major"
    return letter


def _character_tags(filename: str, folder_context: str, suite: Optional[str]) -> list[str]:
    """v1 character extraction: filename word-spotting + suite/kit hints."""
    tags: list[str] = []
    haystack = f"{filename} {folder_context}".lower()
    for word in _CHARACTER_WORDS:
        if re.search(rf"\b{re.escape(word)}\b", haystack):
            tags.append(word)

    # Suite-level character
    if suite:
        for hint_suite, hint_tags in _SUITE_CHARACTER_HINTS.items():
            if hint_suite.lower() in suite.lower():
                tags.extend(hint_tags)

    # Kit-name character
    for kit_name, kit_tags in _KIT_CHARACTER_HINTS.items():
        if kit_name in haystack:
            tags.extend(kit_tags)

    # Dedupe preserving order
    seen = set()
    out = []
    for t in tags:
        if t not in seen:
            seen.add(t)
            out.append(t)
    return out


def _wav_duration_sec(path: Path) -> Optional[float]:
    """Read WAV header for duration. Returns None on parse error."""
    try:
        with wave.open(str(path), "rb") as w:
            frames = w.getnframes()
            rate = w.getframerate()
            if rate <= 0:
                return None
            return round(frames / rate, 3)
    except Exception:
        return None


def _tempo_flexibility(category: str, bpm: Optional[int], filename: str) -> str:
    """Hint about how flexibly this asset adapts to other tempos.
       - 'narrow':  has a BPM in the filename and is a melodic/harmonic loop
                    (musical content locked to that BPM)
       - 'medium':  a drum loop with a BPM marker (re-tunable within ±10%)
       - 'wide':    one-shots (kicks, snares, hats, fx) — tempo-agnostic
       - 'unknown': default
    """
    is_loop = "loop" in filename.lower() or "100" in filename  # crude
    if bpm is None:
        if category.startswith(("drums.", "fx.", "vocal.shout", "vocal.adlib")):
            return "wide"
        return "unknown"
    if category.startswith("drums."):
        return "medium"
    if "loop" in filename.lower():
        return "narrow"
    return "medium"


# ── Asset builder ───────────────────────────────────────────────────────────

def _build_asset(path: Path, *, root: Path, fmt: str, want_duration: bool = False) -> Asset:
    rel = path.relative_to(root)
    rel_parts = rel.parts
    filename = path.name
    folder_context = path.parent.name

    suite = _derive_production_suite(rel_parts)
    template_name = _derive_template_name(filename, rel_parts)
    primary_genre = _derive_genre(filename, rel_parts)

    haystack_for_kv = f"{filename} {folder_context}"
    key, bpm = _extract_key_bpm(haystack_for_kv)

    # Ableton projects always classify as a full-song template — their value
    # is in the bundled arrangement + plugin chains, not in a single element
    # category. Override classify()'s output for .als.
    if fmt == "als":
        category = "template.full_song"
    else:
        category = classify(filename, folder_context=folder_context)
    character = _character_tags(filename, folder_context, suite)
    comp = compatible_genres(primary_genre) if primary_genre else []

    duration = None
    if want_duration and path.suffix.lower() == ".wav":
        duration = _wav_duration_sec(path)

    return Asset(
        id=_file_id(path),
        path=str(rel),
        filename=filename,
        category=category,
        production_suite=suite,
        template_name=template_name,
        primary_genre=primary_genre,
        compatible_genres=comp,
        character_tags=character,
        key=key,
        bpm=bpm,
        tempo_flexibility=_tempo_flexibility(category, bpm, filename),
        duration_sec=duration,
        format=fmt,
    )


# ── Public entry point ──────────────────────────────────────────────────────

def build_index(
    *,
    root: Path = NITONIA_ROOT,
    output_path: Path = DEFAULT_OUTPUT,
    compute_wav_durations: bool = False,
) -> dict:
    """Walk the Nitonia library and write INDEX.json.

    `compute_wav_durations=True` opens each WAV header to compute duration
    (adds ~5-10s for 1400 files). Off by default — generators don't need
    duration for v1.
    """
    logger.info("Indexing Nitonia library at %s", root)

    wav_paths  = _dedupe_by_basename(_walk_assets(".wav", root))
    fxp_paths  = _dedupe_by_basename(_walk_assets(".fxp", root))
    mid_paths  = _dedupe_by_basename(_walk_assets(".mid", root))
    als_paths  = _dedupe_by_basename(_walk_assets(".als", root))

    samples  = [_build_asset(p, root=root, fmt="wav", want_duration=compute_wav_durations)
                for p in wav_paths]
    presets  = [_build_asset(p, root=root, fmt="fxp") for p in fxp_paths]
    midis    = [_build_asset(p, root=root, fmt="mid") for p in mid_paths]
    alses    = [_build_asset(p, root=root, fmt="als") for p in als_paths]

    # Unmatched-category report: which filenames hit other.unknown?
    unmatched = [
        {"path": a.path, "filename": a.filename}
        for collection in (samples, presets, midis)
        for a in collection
        if a.category == "other.unknown"
    ]

    out = {
        "version":      INDEX_VERSION,
        "generated_at": datetime.utcnow().isoformat(timespec="seconds") + "Z",
        "source_root":  str(root),
        "totals": asdict(IndexTotals(
            samples=len(samples),
            presets=len(presets),
            midi_files=len(midis),
            ableton_projects=len(alses),
        )),
        "category_distribution": {
            "samples": dict(Counter(a.category for a in samples).most_common()),
            "presets": dict(Counter(a.category for a in presets).most_common()),
            "midi_files": dict(Counter(a.category for a in midis).most_common()),
        },
        "genre_distribution": {
            "samples": dict(Counter(a.primary_genre for a in samples).most_common()),
            "presets": dict(Counter(a.primary_genre for a in presets).most_common()),
            "midi_files": dict(Counter(a.primary_genre for a in midis).most_common()),
            "ableton_projects": dict(Counter(a.primary_genre for a in alses).most_common()),
        },
        "unmatched_count":          len(unmatched),
        "unmatched_filenames":      unmatched[:50],   # cap dump to first 50 for review
        "samples":                  [asdict(a) for a in samples],
        "presets":                  [asdict(a) for a in presets],
        "midi_files":               [asdict(a) for a in midis],
        "ableton_projects":         [asdict(a) for a in alses],
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(out, indent=2, ensure_ascii=False, default=str))
    logger.info("Wrote INDEX.json: %d samples, %d presets, %d midi, %d als (%d bytes)",
                len(samples), len(presets), len(midis), len(alses),
                output_path.stat().st_size)
    return out
