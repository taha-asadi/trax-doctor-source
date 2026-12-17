"""Phase 2A.0 Step 5 — knowledge base writer.

Takes the nested dict produced by pattern_aggregator.aggregate_all() and
writes it to disk as a tree of JSON files under knowledge_base/.

File layout:
  knowledge_base/
    version.json                          (already exists, schema_version)
    patterns/
      by_genre/
        {genre}/
          harmonic_motion.json
          structural_template.json
          rhythmic_profile.json
          melodic_contour.json
          melodic_contour_intervals.json  (only when owned files exist for this genre)
          production_pattern.json
          voice_leading.json
          transition_pattern.json
      cross_genre/
        universal_chord_progressions.json
        era_signatures.json
    source_attribution/
      owned_inventory.json
      reference_inventory.json
      midi_archive_inventory.json
"""

from __future__ import annotations

import json
import logging
import os
import tempfile
from pathlib import Path

logger = logging.getLogger(__name__)


DEFAULT_KB_ROOT = Path(__file__).resolve().parent.parent / "knowledge_base"


# ── Path normalization ─────────────────────────────────────────────────────

def _safe_path_segment(s: str) -> str:
    """Make a string safe to use as a directory name. Genre tags shouldn't
    contain anything weird, but we still strip slashes and spaces."""
    return (s or "_unknown").replace("/", "_").replace(" ", "_").lower()


def _write_json_atomic(path: Path, payload) -> None:
    """Write a JSON file atomically (write to tmp then rename). Keeps the
    knowledge base in a consistent state if a write is interrupted."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w", dir=str(path.parent), prefix=f".{path.name}.", suffix=".tmp",
        encoding="utf-8", delete=False,
    ) as f:
        json.dump(payload, f, indent=2, ensure_ascii=False, default=_json_default)
        tmp_name = f.name
    os.replace(tmp_name, str(path))


def _json_default(o):
    """JSON encoder fallback for objects DuckDB returns (Decimal, datetime tuples)."""
    if hasattr(o, "isoformat"):
        return o.isoformat()
    if hasattr(o, "__float__"):
        return float(o)
    return str(o)


# ── Public entry point ─────────────────────────────────────────────────────

def write_knowledge_base(aggregation: dict, *, root: Path = None) -> dict:
    """Materialize the aggregation as a tree of JSON files. Returns a manifest
    describing what was written (paths + sizes) — useful for the Step 5 runner
    to print a summary without re-walking the tree."""
    root = Path(root) if root else DEFAULT_KB_ROOT
    manifest: dict = {"root": str(root), "files": []}

    # ── by_genre/ ──
    by_genre = aggregation.get("by_genre", {})
    for genre, patterns in sorted(by_genre.items()):
        genre_dir = root / "patterns" / "by_genre" / _safe_path_segment(genre)
        for pattern_type, payload in sorted(patterns.items()):
            out_path = genre_dir / f"{pattern_type}.json"
            _write_json_atomic(out_path, payload)
            manifest["files"].append({
                "path":  str(out_path.relative_to(root)),
                "bytes": out_path.stat().st_size,
                "genre": genre,
                "pattern_type": pattern_type,
            })

    # ── cross_genre/ ──
    cross_genre = aggregation.get("cross_genre", {})
    cross_dir = root / "patterns" / "cross_genre"
    for name, payload in sorted(cross_genre.items()):
        out_path = cross_dir / f"{name}.json"
        _write_json_atomic(out_path, payload)
        manifest["files"].append({
            "path":  str(out_path.relative_to(root)),
            "bytes": out_path.stat().st_size,
            "scope": "cross_genre",
            "name":  name,
        })

    # ── source_attribution/ ──
    sa = aggregation.get("source_attribution", {})
    sa_dir = root / "source_attribution"
    for name, payload in sorted(sa.items()):
        out_path = sa_dir / f"{name}.json"
        _write_json_atomic(out_path, payload)
        manifest["files"].append({
            "path":  str(out_path.relative_to(root)),
            "bytes": out_path.stat().st_size,
            "scope": "source_attribution",
            "name":  name,
        })

    # ── Low-sample genre marker ──
    # A genre is "low_sample" when the canonical file-count pattern (we use
    # structural_template since it has exactly one row per source ALS/MIDI
    # file) has fewer than LOW_SAMPLE_THRESHOLD samples. Phase 2A.1 generators
    # and the runtime analyzer should treat outputs from these buckets as
    # uncertainty-flagged.
    from extraction.pattern_aggregator import LOW_SAMPLE_THRESHOLD
    low_sample_genres: list[str] = []
    for genre, patterns in by_genre.items():
        struct = patterns.get("structural_template") or {}
        n = struct.get("sample_count", 0) or 0
        if n < LOW_SAMPLE_THRESHOLD:
            low_sample_genres.append(genre)
    low_sample_genres.sort()

    # ── Top-level manifest ──
    meta_path = root / "patterns" / "_manifest.json"
    _write_json_atomic(meta_path, {
        "meta":               aggregation.get("meta", {}),
        "by_genre_count":     len(by_genre),
        "files_written":      len(manifest["files"]),
        "total_bytes":        sum(f["bytes"] for f in manifest["files"]),
        "genres":             sorted(by_genre.keys()),
        "low_sample_genres":  low_sample_genres,
    })
    manifest["files"].append({
        "path":  str(meta_path.relative_to(root)),
        "bytes": meta_path.stat().st_size,
        "scope": "manifest",
        "name":  "_manifest",
    })

    return manifest
