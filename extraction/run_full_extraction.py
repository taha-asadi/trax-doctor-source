"""Phase 2A.0 Step 6 — full extraction runner.

Walks all source trees, dispatches extraction across multiprocessing workers,
merges per-worker DuckDBs into the persistent extraction cache, then runs
the aggregator + knowledge_base_writer to materialize the final KB tree.

Architecture:
  - Workers each open their own DuckDB file. DuckDB doesn't support concurrent
    writes from multiple processes on a single DB; per-worker files are the
    safe pattern.
  - file_id is deterministic (SHA1 of absolute path), so INSERT OR REPLACE
    cleanly dedupes during the merge phase.
  - ALS extraction uses fewer workers (XML parsing is memory-heavy).
    MIDI extraction uses more workers (each MIDI is small).

Output:
  ~/trax-doctor-extraction-cache/extraction.duckdb   (persistent cache)
  ~/trax-doctor/knowledge_base/patterns/...          (materialized KB)
  ~/trax-doctor/knowledge_base/source_attribution/...

Run: python -m extraction.run_full_extraction
"""

from __future__ import annotations

import logging
import multiprocessing as mp
import os
import shutil
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path
from typing import Optional

# Suppress mido warning leakage at scale — we capture errors structurally
logging.basicConfig(level=logging.ERROR)
logging.getLogger("extraction.midi_extractor").setLevel(logging.ERROR)
logging.getLogger("extraction.als_extractor").setLevel(logging.ERROR)


KNOWLEDGE   = Path("./local-inputs")
OWNED_ROOT  = KNOWLEDGE / "owned/als-projects"
REF_ROOT    = KNOWLEDGE / "reference/third-party-remakes"
MIDI_ROOT   = KNOWLEDGE / "reference/midi-archive/trance-edm"
NITONIA_ROOT = KNOWLEDGE / "nitonia-library"
BRAIN_DOCX  = KNOWLEDGE / "tasadi-brain/tasadi_brain_v02.docx"

# Backup-style folder names skipped when walking project trees (and inside
# version_selector for canonical-version picks).
_SKIP_DIR_NAMES = {"backup", "backups", "project backups"}

# All tables to merge from worker DBs into the main DB
_ALL_TABLES = [
    "files", "harmonic_motion", "rhythmic_profile", "rhythmic_element",
    "structural_template", "melodic_contour", "production_pattern",
    "voice_leading", "transition_pattern", "source_attribution",
    "extraction_runs", "als_version_selection",
]


# ── Inventory ──────────────────────────────────────────────────────────────

def find_project_folders(root: Path) -> list[Path]:
    """Return every directory under `root` that has at least one .als at its
    immediate root (not nested). Skips Backup-style subfolders during the walk."""
    out: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d.lower() not in _SKIP_DIR_NAMES]
        if any(f.lower().endswith(".als") for f in filenames):
            out.append(Path(dirpath))
    return sorted(out)


def find_midi_files(root: Path) -> list[Path]:
    return sorted(Path(root).glob("*.mid"))


def derive_owned_bucket(_folder: Path) -> tuple[str, str | None]:
    return "owned/als-projects", None


def derive_reference_bucket(folder: Path) -> tuple[str, str | None]:
    """Reference projects sit under third-party-remakes/<Bucket>/.../<Project>.
    The first path component after third-party-remakes IS the genre bucket."""
    parts = folder.relative_to(REF_ROOT).parts
    bucket = parts[0] if parts else None
    from extraction.metadata_extractor import GENRE_FOLDER_TO_TAG
    expected_genre = GENRE_FOLDER_TO_TAG.get(bucket)
    return bucket or "unknown_bucket", expected_genre


def find_nitonia_project_folders(root: Path) -> list[Path]:
    """Nitonia templates often appear twice (Production Suites/<Suite>/.../<Template>
    AND Templates/<Template>/...). Dedupe by canonical .als basename so we extract
    each unique template once.

    Returns the project folders (immediate parents of the canonical .als files).
    """
    all_folders = find_project_folders(root)
    seen_basenames: set[str] = set()
    keep: list[Path] = []
    # Sort so Production Suites/ paths come before Templates/ — Production
    # Suites is the "primary" packaging. Deterministic.
    for folder in sorted(all_folders, key=lambda p: (0 if "Production Suites" in p.parts else 1, str(p))):
        als = [f for f in folder.iterdir() if f.is_file() and f.suffix.lower() == ".als"]
        if not als:
            continue
        # Use the first .als basename as the dedup key — version_selector will
        # pick the canonical anyway, but we want at least one per unique template
        basenames = [a.name for a in als]
        key = min(basenames)
        if key in seen_basenames:
            continue
        seen_basenames.add(key)
        keep.append(folder)
    return keep


def derive_nitonia_bucket(folder: Path) -> tuple[str, str | None]:
    """The 'bucket_origin' for Nitonia is the suite/template folder name
    (one level beneath Production Suites/ or Templates/)."""
    parts = folder.relative_to(NITONIA_ROOT).parts
    bucket = parts[1] if len(parts) > 1 else (parts[0] if parts else "unknown_bucket")
    # The metadata_extractor will derive the real genre from filename bracket +
    # suite fallback. We pass None as the hint because we don't want to override
    # what the filename says.
    return bucket, None


# ── Worker functions ──────────────────────────────────────────────────────

# ── Per-process state ─────────────────────────────────────────────────────
# DuckDB locks the database file per process. To make MP safe we give EACH
# worker process its own DB file, set up via Pool's initializer. The DB path
# lives in a module global within each worker.

_WORKER_DB_PATH: Optional[str] = None
_WORKER_CONN = None


def _init_worker(tmpdir_str: str, prefix: str) -> None:
    """Pool initializer — runs once per worker process. Derives a unique DB
    path from the worker's PID so concurrent workers never collide."""
    global _WORKER_DB_PATH, _WORKER_CONN
    pid = os.getpid()
    _WORKER_DB_PATH = str(Path(tmpdir_str) / f"{prefix}_pid{pid}.duckdb")
    from extraction import extraction_db
    _WORKER_CONN = extraction_db.connect(Path(_WORKER_DB_PATH))
    extraction_db.init_schema(_WORKER_CONN)


def _als_worker(args):
    """Process one ALS project folder. Reuses the per-process DB connection
    set up by _init_worker()."""
    folder_str, source_type, genre_tag, bucket_origin = args
    from extraction.als_extractor import extract_als
    try:
        res = extract_als(Path(folder_str), source_type, genre_tag, bucket_origin, conn=_WORKER_CONN)
        return {
            "folder":  folder_str,
            "status":  res.status,
            "file_id": res.file_id,
            "error":   res.error_message,
            "notes":   res.extraction_notes,
        }
    except Exception as exc:
        return {
            "folder":  folder_str,
            "status":  "crash",
            "error":   f"{type(exc).__name__}: {exc}",
        }


def _midi_worker(args):
    """Process one MIDI file."""
    path_str, source_type, genre_tag, bucket_origin = args
    from extraction.midi_extractor import extract_midi
    try:
        res = extract_midi(Path(path_str), source_type, genre_tag, bucket_origin, conn=_WORKER_CONN)
        return {
            "path":              path_str,
            "status":            res.status,
            "file_id":           res.file_id,
            "midi_type":         res.midi_type,
            "midi_completeness": res.midi_completeness,
            "error":             res.error_message,
        }
    except Exception as exc:
        return {
            "path":   path_str,
            "status": "crash",
            "error":  f"{type(exc).__name__}: {exc}",
        }


# ── Worker DB plumbing ────────────────────────────────────────────────────

def _merge_worker_dbs(main_conn, worker_db_paths: list[Path]) -> None:
    """Attach each worker DB and INSERT OR REPLACE its rows into main."""
    for i, wdb in enumerate(worker_db_paths):
        if not wdb.exists():
            continue
        alias = f"worker_{i}"
        try:
            main_conn.execute(f"ATTACH '{wdb}' AS {alias} (READ_ONLY)")
        except Exception as exc:
            print(f"  [skip] could not attach {wdb.name}: {exc}")
            continue
        for table in _ALL_TABLES:
            try:
                main_conn.execute(f"INSERT OR REPLACE INTO {table} SELECT * FROM {alias}.{table}")
            except Exception as exc:
                # Table may not exist in this worker — that's normal
                pass
        main_conn.execute(f"DETACH {alias}")


# ── Phase runners ─────────────────────────────────────────────────────────

def run_als_phase(
    folders: list[tuple[Path, str, str | None, str]],
    *, n_workers: int, tmpdir: Path, label: str,
) -> list[dict]:
    """`folders` = list of (folder_path, source_type, genre_tag, bucket_origin)."""
    if not folders:
        return []
    args_list = [(str(folder), st, gt, bo) for folder, st, gt, bo in folders]
    print(f"  ALS [{label}]: dispatching {len(args_list)} folders across {n_workers} workers…")
    started = time.time()
    results: list[dict] = []
    last_print = started
    ctx = mp.get_context("spawn")
    with ctx.Pool(
        n_workers,
        initializer=_init_worker,
        initargs=(str(tmpdir), f"als_{label}"),
    ) as pool:
        for i, r in enumerate(pool.imap_unordered(_als_worker, args_list, chunksize=1)):
            results.append(r)
            now = time.time()
            if now - last_print >= 10 or i + 1 == len(args_list):
                print(f"    [{label}] progress: {i+1}/{len(args_list)} "
                      f"({(i+1)/len(args_list)*100:.0f}%) — "
                      f"elapsed {now - started:.0f}s")
                last_print = now
    return results


def run_midi_phase(
    paths: list[Path],
    *, n_workers: int, tmpdir: Path,
) -> list[dict]:
    if not paths:
        return []
    args_list = [
        (str(p), "community_midi", "trance", "trance-edm") for p in paths
    ]
    print(f"  MIDI: dispatching {len(args_list)} files across {n_workers} workers…")
    started = time.time()
    results: list[dict] = []
    last_print = started
    ctx = mp.get_context("spawn")
    with ctx.Pool(
        n_workers,
        initializer=_init_worker,
        initargs=(str(tmpdir), "midi"),
    ) as pool:
        for i, r in enumerate(pool.imap_unordered(_midi_worker, args_list, chunksize=20)):
            results.append(r)
            now = time.time()
            if now - last_print >= 10 or i + 1 == len(args_list):
                print(f"    [MIDI] progress: {i+1}/{len(args_list)} "
                      f"({(i+1)/len(args_list)*100:.0f}%) — "
                      f"elapsed {now - started:.0f}s")
                last_print = now
    return results


# ── Main ──────────────────────────────────────────────────────────────────

def main():
    overall_start = time.time()
    print("=" * 78)
    print("PHASE 2A.0 STEP 6 — FULL EXTRACTION RUN")
    print("=" * 78)

    # Inventory
    print("\n[1/7] Inventorying source trees…")
    owned_folders   = find_project_folders(OWNED_ROOT)
    ref_folders     = find_project_folders(REF_ROOT)
    midi_files      = find_midi_files(MIDI_ROOT)
    nitonia_folders = find_nitonia_project_folders(NITONIA_ROOT) if NITONIA_ROOT.exists() else []
    print(f"  owned project folders:     {len(owned_folders)}")
    print(f"  reference project folders: {len(ref_folders)}")
    print(f"  nitonia template folders:  {len(nitonia_folders)}")
    print(f"  community MIDI files:      {len(midi_files)}")
    print(f"  total source units:        "
          f"{len(owned_folders) + len(ref_folders) + len(nitonia_folders) + len(midi_files)}")

    # Worker tmp dir
    with tempfile.TemporaryDirectory(prefix="trax_extract_") as tmpdir_str:
        tmpdir = Path(tmpdir_str)

        # CPU sizing — ALS extraction is memory-heavy (large .als XML),
        # MIDI is light. Use modest concurrency for ALS, more for MIDI.
        cpu = mp.cpu_count()
        als_workers  = max(2, min(4, cpu - 1))
        midi_workers = max(4, min(8, cpu))
        print(f"\n  CPU count: {cpu}  →  ALS workers: {als_workers}  MIDI workers: {midi_workers}")

        # ── 2. OWNED ALS ──
        print("\n[2/7] Extracting owned ALS projects…")
        owned_args = [(f, "owned", None, "owned/als-projects") for f in owned_folders]
        owned_results = run_als_phase(owned_args, n_workers=als_workers, tmpdir=tmpdir, label="owned")

        # ── 3. REFERENCE ALS ──
        print("\n[3/7] Extracting reference ALS projects…")
        ref_args = []
        for f in ref_folders:
            bucket, expected_genre = derive_reference_bucket(f)
            ref_args.append((f, "reference_remake", expected_genre, bucket))
        ref_results = run_als_phase(ref_args, n_workers=als_workers, tmpdir=tmpdir, label="reference")

        # ── 4. NITONIA TEMPLATES ──
        print("\n[4/7] Extracting Nitonia templates…")
        nitonia_args = []
        for f in nitonia_folders:
            bucket, expected_genre = derive_nitonia_bucket(f)
            nitonia_args.append((f, "nitonia_template", expected_genre, bucket))
        nitonia_results = run_als_phase(nitonia_args, n_workers=als_workers, tmpdir=tmpdir, label="nitonia") if nitonia_args else []

        # ── 5. COMMUNITY MIDI ──
        print("\n[5/7] Extracting community MIDIs…")
        midi_results = run_midi_phase(midi_files, n_workers=midi_workers, tmpdir=tmpdir)

        # ── 6. Merge worker DBs ──
        print("\n[6/7] Merging worker DBs into main cache…")
        from extraction import extraction_db
        if extraction_db.DB_PATH.exists():
            extraction_db.DB_PATH.unlink()
            print(f"  removed stale cache at {extraction_db.DB_PATH}")
        main_conn = extraction_db.connect(extraction_db.DB_PATH)
        extraction_db.init_schema(main_conn)

        all_worker_dbs = sorted(tmpdir.glob("*.duckdb"))
        print(f"  merging {len(all_worker_dbs)} worker DBs…")
        for wdb in all_worker_dbs:
            print(f"    {wdb.name}  ({wdb.stat().st_size:,} bytes)")
        _merge_worker_dbs(main_conn, all_worker_dbs)

        counts = extraction_db.table_row_counts(main_conn)
        print(f"  final DB row counts:")
        for t, c in counts.items():
            print(f"    {t:24s} {c}")

        # ── 7. Aggregate + write knowledge base ──
        print("\n[7/7] Aggregating + writing knowledge base…")
        from extraction.pattern_aggregator import aggregate_all
        from extraction.knowledge_base_writer import write_knowledge_base, DEFAULT_KB_ROOT

        # Clean existing patterns/ + source_attribution/ before writing fresh
        for sub in ("patterns/by_genre", "patterns/cross_genre", "source_attribution"):
            sub_path = DEFAULT_KB_ROOT / sub
            if sub_path.exists():
                shutil.rmtree(sub_path)

        aggregation = aggregate_all(main_conn)
        manifest = write_knowledge_base(aggregation, root=DEFAULT_KB_ROOT)
        n_files     = len(manifest["files"])
        total_bytes = sum(f["bytes"] for f in manifest["files"])
        print(f"  wrote {n_files} files, {total_bytes:,} bytes")

        # Also write brain.json if not already written
        try:
            from extraction.brain_ingester import ingest_brain
            if BRAIN_DOCX.exists():
                brain_out = DEFAULT_KB_ROOT / "brain.json"
                ingest_brain(BRAIN_DOCX, output_path=brain_out)
                print(f"  wrote brain.json ({brain_out.stat().st_size:,} bytes)")
        except Exception as exc:
            print(f"  brain_ingester skipped: {exc}")

        # ── REPORT ──
        elapsed = time.time() - overall_start
        print()
        print("=" * 78)
        print(f"DONE — total elapsed: {elapsed/60:.1f} min ({elapsed:.0f}s)")
        print("=" * 78)
        _print_report(main_conn, owned_results, ref_results, nitonia_results, midi_results,
                      manifest=manifest)

        main_conn.close()


def _print_report(main_conn, owned_res, ref_res, nitonia_res, midi_res, *, manifest):
    """Final extraction report."""
    n_owned_ok      = sum(1 for r in owned_res if r["status"] in ("ok", "partial"))
    n_owned_err     = sum(1 for r in owned_res if r["status"] not in ("ok", "partial"))
    n_ref_ok        = sum(1 for r in ref_res if r["status"] in ("ok", "partial"))
    n_ref_err       = sum(1 for r in ref_res if r["status"] not in ("ok", "partial"))
    n_nitonia_ok    = sum(1 for r in nitonia_res if r["status"] in ("ok", "partial"))
    n_nitonia_err   = sum(1 for r in nitonia_res if r["status"] not in ("ok", "partial"))
    midi_status_dist = Counter(r["status"] for r in midi_res)

    print(f"\n  Files attempted:")
    print(f"    owned ALS:        {len(owned_res)}   ok/partial={n_owned_ok}  err={n_owned_err}")
    print(f"    reference ALS:    {len(ref_res)}   ok/partial={n_ref_ok}  err={n_ref_err}")
    print(f"    nitonia ALS:      {len(nitonia_res)}    ok/partial={n_nitonia_ok}  err={n_nitonia_err}")
    print(f"    community MIDIs:  {len(midi_res)}  {dict(midi_status_dist)}")

    # Genre distribution from files table
    print(f"\n  Genre distribution in files table:")
    rows = main_conn.execute(
        "SELECT genre_tag, COUNT(*) FROM files WHERE genre_tag IS NOT NULL "
        "GROUP BY genre_tag ORDER BY COUNT(*) DESC"
    ).fetchall()
    for gt, c in rows:
        print(f"    {gt or '(null)':32s} {c}")

    # Low-sample flag at full scale — read from the manifest's by-genre files
    print(f"\n  Low-sample flag check (per genre):")
    low_sample_genres = []
    for f in manifest["files"]:
        if f.get("scope") != "by_genre":
            continue
        # Skim the file for data_quality_notes
        from pathlib import Path
        import json
        kb_root = Path(manifest["root"])
        payload = json.loads((kb_root / f["path"]).read_text())
        if payload.get("data_quality_notes") == "low_sample":
            low_sample_genres.append(f"{f['genre']}/{f['pattern_type']}")
    if low_sample_genres:
        print(f"    {len(low_sample_genres)} (genre,pattern_type) combos still low_sample:")
        for x in low_sample_genres[:20]:
            print(f"      {x}")
        if len(low_sample_genres) > 20:
            print(f"      … and {len(low_sample_genres) - 20} more")
    else:
        print(f"    none — all genre×pattern_type combos have N>=3")

    # Top-3 data-rich genres
    print(f"\n  Top genres by total pattern rows:")
    top = main_conn.execute(
        """SELECT f.genre_tag, COUNT(*) AS files,
                  (SELECT COUNT(*) FROM melodic_contour mc JOIN files f2 USING(file_id) WHERE f2.genre_tag=f.genre_tag) AS contour_rows,
                  (SELECT COUNT(*) FROM voice_leading vl JOIN files f2 USING(file_id) WHERE f2.genre_tag=f.genre_tag) AS vl_rows
           FROM files f WHERE f.genre_tag IS NOT NULL
           GROUP BY f.genre_tag ORDER BY files DESC LIMIT 5"""
    ).fetchall()
    for gt, fcnt, ccnt, vcnt in top:
        print(f"    {gt:32s} files={fcnt:5d}  contour={ccnt:6d}  voice_leading={vcnt}")

    # Final KB stats
    total_bytes = sum(f["bytes"] for f in manifest["files"])
    by_scope = Counter(f.get("scope", "by_genre") for f in manifest["files"])
    print(f"\n  Final knowledge_base/:")
    print(f"    total files written:  {len(manifest['files'])}")
    print(f"    total size:           {total_bytes:,} bytes ({total_bytes/1024:.1f} KB)")
    print(f"    by scope:             {dict(by_scope)}")


if __name__ == "__main__":
    main()
