"""Selects the canonical .als file per project folder (Phase 2A.0 Step 2 addendum 2).

Producer project folders accumulate dozens of working versions during a
production lifecycle. Naive extraction would pollute the knowledge base
with abandoned drafts that don't represent the finished work. This module
enforces exactly ONE canonical .als per project folder, with a deterministic
priority chain. Every selection gets logged to als_version_selection for audit.

Priority order (try each until exactly one candidate remains):
  1. Highest version number in filename (rightmost match wins for filenames
     like "Project 2020 v38.als" — the leftmost number is usually metadata
     like a year, not a version)
  2. Lowest penalty score (backup/old/draft/pre/post/copy/wip/test/archive
     substrings; autosave brackets; Finder-copy " 2.als" suffixes)
  3. Most recent filesystem modification timestamp
  4. Largest file size (more dev usually = bigger)
  5. Alphabetical last (deterministic absolute fallback)

Subfolders named Backup/Backups/Project Backups/_Backup/_Archive/_OLD are
NEVER scanned — the selector operates on the project folder root only.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


# ── Regexes ──────────────────────────────────────────────────────────────────

# v-prefixed version: " v38", "_v38", "-v38", " ver38", " version 38", "_version_38".
# Captures the digit group. Anchored so we don't false-match "halve3" or similar.
_VERSION_PREFIX_RE = re.compile(
    r'(?:^|[\s_\-])v(?:er(?:sion)?)?[\s_]*(\d+)(?=[\s.\-_]|$)',
    re.IGNORECASE,
)

# Standalone numeric suffix BEFORE the .ext, separated by _ or - (NOT space).
# Space-separated suffixes like "track 2.als" are Finder copy naming, not
# version numbers — those get caught by the trailing-num penalty instead.
_NUMERIC_SUFFIX_RE = re.compile(
    r'[_\-](\d+)(?=\.[^.]+$)',
)

# Penalty signals — category-based so we never double-count overlapping
# substrings (e.g. "backup" and "bak" within the same filename).
_PENALTY_CATEGORIES: dict[str, re.Pattern] = {
    "backup":  re.compile(r'(?:^|[\s_\-\.])(?:backup|_?bak)(?=[\s_\-\.]|$)', re.IGNORECASE),
    "old":     re.compile(r'(?:^|[\s_\-\.])_?old(?=[\s_\-\.]|$)', re.IGNORECASE),
    "pre":     re.compile(r'(?:^|[\s_\-\.])_?pre[\s_\-\.]', re.IGNORECASE),
    "post":    re.compile(r'(?:^|[\s_\-\.])_?post[\s_\-\.]', re.IGNORECASE),
    "draft":   re.compile(r'(?:^|[\s_\-\.])_?draft(?=[\s_\-\.]|$)', re.IGNORECASE),
    "archive": re.compile(r'(?:^|[\s_\-\.])_?archive(?=[\s_\-\.]|$)', re.IGNORECASE),
    "copy":    re.compile(r'(?:^|[\s_\-\.])copy(?=[\s_\-\.\d]|$)', re.IGNORECASE),
    "wip":     re.compile(r'(?:^|[\s_\-\.])_?wip(?=[\s_\-\.]|$)', re.IGNORECASE),
    "test":    re.compile(r'(?:^|[\s_\-\.])_?test(?=[\s_\-\.]|$)', re.IGNORECASE),
}

# Ableton autosave format: "[2024-01-15 123456]" (date space numeric ID)
_BRACKET_RE = re.compile(r'\[[\d\s\-:]+\]')

# Finder copy naming: " 2.als", " 3.als" with a space before the digit
_TRAILING_NUM_RE = re.compile(r' \d+\.als$', re.IGNORECASE)

# Subfolders we never scan for canonical .als candidates
_SKIP_SUBFOLDER_NAMES = {"backup", "backups", "project backups"}


# ── Data class ───────────────────────────────────────────────────────────────

@dataclass
class VersionSelection:
    project_folder:   str
    selected_als:     Optional[str]    # filename only, or None when no selection
    selected_path:    Optional[str]    # absolute path, or None when no selection
    version_detected: str              # "v38" | "by_penalty" | "by_mtime" | "by_size" |
                                       # "alphabetical" | "single_file" | "none"
    candidates_count: int
    reasoning:        str
    warnings:         list[str] = field(default_factory=list)

    def to_db_row(self) -> dict:
        """Shape suitable for INSERT into als_version_selection."""
        return {
            "project_folder":   self.project_folder,
            "selected_als":     self.selected_als,
            "selected_path":    self.selected_path,
            "version_detected": self.version_detected,
            "candidates_count": self.candidates_count,
            "reasoning":        self.reasoning,
            "warnings_json":    json.dumps(self.warnings) if self.warnings else None,
        }


# ── Public entry point ───────────────────────────────────────────────────────

def select_canonical_als(project_folder: str | Path) -> VersionSelection:
    """Pick exactly one .als from a project folder root.

    Does NOT recurse into Backup-style subfolders. Returns a VersionSelection
    with selected_als=None when no eligible .als exists at the folder root.
    """
    folder = Path(project_folder)
    if not folder.is_dir():
        return VersionSelection(
            project_folder=str(folder),
            selected_als=None, selected_path=None,
            version_detected="none", candidates_count=0,
            reasoning="not a directory",
        )

    # Collect root-level .als candidates + detect if subfolders have stray .als
    candidates: list[Path] = []
    has_subfolder_als = False
    warnings: list[str] = []
    for entry in sorted(folder.iterdir()):
        if entry.is_file() and entry.suffix.lower() == ".als":
            candidates.append(entry)
        elif entry.is_dir():
            name = entry.name.lower()
            if name in _SKIP_SUBFOLDER_NAMES or entry.name.startswith("_"):
                continue   # silently skip Backup / _Archive style folders
            if not has_subfolder_als:
                try:
                    for sub in entry.iterdir():
                        if sub.is_file() and sub.suffix.lower() == ".als":
                            has_subfolder_als = True
                            break
                except (OSError, PermissionError):
                    pass

    # Empty / no root-level .als — needs human review only if subfolders have any
    if not candidates:
        if has_subfolder_als:
            warnings.append(
                "no .als at folder root, but subfolders contain .als files — needs human review"
            )
            return VersionSelection(
                project_folder=str(folder),
                selected_als=None, selected_path=None,
                version_detected="none", candidates_count=0,
                reasoning="no .als at root, .als found in subfolders",
                warnings=warnings,
            )
        return VersionSelection(
            project_folder=str(folder),
            selected_als=None, selected_path=None,
            version_detected="none", candidates_count=0,
            reasoning="no .als files in folder root",
        )

    candidates_count = len(candidates)

    # Single-file shortcut
    if len(candidates) == 1:
        c = candidates[0]
        return VersionSelection(
            project_folder=str(folder),
            selected_als=c.name, selected_path=str(c),
            version_detected="single_file", candidates_count=1,
            reasoning=f"only .als in folder: {c.name}",
        )

    # ── Step 1: highest version number ──
    version_map: dict[Path, int] = {}
    for c in candidates:
        v = extract_version_number(c.name)
        if v is not None:
            version_map[c] = v

    detected_version: Optional[int] = None
    if version_map:
        max_version = max(version_map.values())
        max_version_files = [c for c, v in version_map.items() if v == max_version]
        if len(max_version_files) == 1:
            c = max_version_files[0]
            return VersionSelection(
                project_folder=str(folder),
                selected_als=c.name, selected_path=str(c),
                version_detected=f"v{max_version}",
                candidates_count=candidates_count,
                reasoning=f"highest version v{max_version} among {candidates_count} candidates",
                warnings=warnings,
            )
        # Tie at max version — narrow candidates and fall through
        candidates = max_version_files
        detected_version = max_version

    # ── Step 2: penalty ranking ──
    penalty_map = {c: compute_penalty(c.name) for c in candidates}
    min_penalty = min(penalty_map.values())
    min_penalty_files = [c for c, p in penalty_map.items() if p == min_penalty]
    if len(min_penalty_files) == 1:
        c = min_penalty_files[0]
        ver_prefix = f"v{detected_version}, " if detected_version is not None else ""
        return VersionSelection(
            project_folder=str(folder),
            selected_als=c.name, selected_path=str(c),
            version_detected="by_penalty",
            candidates_count=candidates_count,
            reasoning=f"{ver_prefix}lowest penalty score ({min_penalty}) over backup/old/draft alternatives",
            warnings=warnings,
        )
    candidates = min_penalty_files

    # ── Step 3: filesystem mtime ──
    mtimes = {c: c.stat().st_mtime for c in candidates}
    max_mtime = max(mtimes.values())
    max_mtime_files = [c for c, m in mtimes.items() if m == max_mtime]
    if len(max_mtime_files) == 1:
        c = max_mtime_files[0]
        return VersionSelection(
            project_folder=str(folder),
            selected_als=c.name, selected_path=str(c),
            version_detected="by_mtime",
            candidates_count=candidates_count,
            reasoning="most recent modification timestamp",
            warnings=warnings,
        )
    candidates = max_mtime_files

    # ── Step 4: file size ──
    sizes = {c: c.stat().st_size for c in candidates}
    max_size = max(sizes.values())
    max_size_files = [c for c, s in sizes.items() if s == max_size]
    if len(max_size_files) == 1:
        c = max_size_files[0]
        return VersionSelection(
            project_folder=str(folder),
            selected_als=c.name, selected_path=str(c),
            version_detected="by_size",
            candidates_count=candidates_count,
            reasoning=f"largest file size ({max_size:,} bytes)",
            warnings=warnings,
        )
    candidates = max_size_files

    # ── Step 5: alphabetical last (deterministic absolute fallback) ──
    c = sorted(candidates, key=lambda c: c.name)[-1]
    return VersionSelection(
        project_folder=str(folder),
        selected_als=c.name, selected_path=str(c),
        version_detected="alphabetical",
        candidates_count=candidates_count,
        reasoning="alphabetically last among tied candidates",
        warnings=warnings,
    )


# ── Helpers exposed for testing ──────────────────────────────────────────────

def extract_version_number(filename: str) -> Optional[int]:
    """Return the version number for a filename, or None if no version found.

    When multiple v-prefixed numbers exist ('Project 2020 v38.als'), the
    RIGHTMOST match wins — the leftmost is almost always metadata like a year.
    Falls back to underscore/hyphen numeric suffix ('Project_38.als').
    """
    matches = list(_VERSION_PREFIX_RE.finditer(filename))
    if matches:
        return int(matches[-1].group(1))
    m = _NUMERIC_SUFFIX_RE.search(filename)
    if m:
        return int(m.group(1))
    return None


def compute_penalty(filename: str) -> int:
    """Compute filename penalty (lower = better)."""
    penalty = 0
    for cat_name, pat in _PENALTY_CATEGORIES.items():
        if pat.search(filename):
            penalty += 10
    if _BRACKET_RE.search(filename):
        penalty += 5
    if _TRAILING_NUM_RE.search(filename):
        penalty += 5
    return penalty


# ── DB helper ────────────────────────────────────────────────────────────────

def record_selection(conn, sel: VersionSelection) -> None:
    """Insert/replace the selection in als_version_selection."""
    row = sel.to_db_row()
    conn.execute(
        """
        INSERT OR REPLACE INTO als_version_selection
            (project_folder, selected_als, selected_path,
             version_detected, candidates_count, reasoning, warnings_json)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            row["project_folder"],
            row["selected_als"],
            row["selected_path"],
            row["version_detected"],
            row["candidates_count"],
            row["reasoning"],
            row["warnings_json"],
        ),
    )
