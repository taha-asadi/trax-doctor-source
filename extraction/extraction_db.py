"""DuckDB schema + connection helpers for the Phase 2A.0 extraction pipeline.

Lives at ~/trax-doctor-extraction-cache/extraction.duckdb (outside repo).
The database is the intermediate store between per-file extraction and the
per-genre aggregation that writes JSON to knowledge_base/.

Schema design: hybrid normalized / JSON-column. Scalar fields the aggregator
filters on go in dedicated columns. Nested arrays the aggregator iterates
whole (progressions, sections, plugin chains) go in JSON-string columns.
"""

from __future__ import annotations

import os
from pathlib import Path

import duckdb

# Cache directory lives outside the repo so source-attribution paths and
# raw per-file extraction state are never accidentally committed.
CACHE_DIR = Path(os.path.expanduser("~/trax-doctor-extraction-cache"))
DB_PATH   = CACHE_DIR / "extraction.duckdb"


# ── Schema DDL ────────────────────────────────────────────────────────────────

SCHEMA_DDL = [
    # File registry — one row per extracted file (regardless of source type).
    # bucket_origin preserves the original folder-bucket label even when
    # genre_tag gets resolved differently post-parse (e.g. Tasadi Remixes
    # → trance after per-file detection). This lets us query by curatorial
    # organization later, not just by inferred genre.
    #
    # midi_type / midi_completeness populated only for source_type='community_midi'
    # — they describe what the .mid contained (full track vs lead-only vs loop)
    # so downstream aggregation can weight community MIDIs by completeness.
    """
    CREATE TABLE IF NOT EXISTS files (
        file_id            VARCHAR PRIMARY KEY,
        source_type        VARCHAR NOT NULL,
        genre_tag          VARCHAR,
        genre_confidence   DOUBLE,
        bucket_origin      VARCHAR,
        file_path          VARCHAR NOT NULL,
        file_size          BIGINT,
        file_modified      TIMESTAMP,
        extracted_at       TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        data_quality       VARCHAR DEFAULT 'full',
        issue_flags        VARCHAR,
        midi_type          VARCHAR,
        midi_completeness  VARCHAR
    );
    """,

    # Pattern type 1 — Harmonic Motion (one row per file).
    # key_signature_normalized stores 'minor' or 'major' extracted from
    # detected_key at insert time so aggregation can filter on it without
    # re-parsing strings.
    """
    CREATE TABLE IF NOT EXISTS harmonic_motion (
        file_id                     VARCHAR PRIMARY KEY REFERENCES files(file_id),
        detected_key                VARCHAR,
        key_signature_normalized    VARCHAR,
        key_confidence              DOUBLE,
        unique_chord_count          INTEGER,
        max_chord_dominance         DOUBLE,
        has_dominant_resolution     BOOLEAN,
        modal_color                 VARCHAR,
        progressions_json           VARCHAR
    );
    """,

    # Pattern type 2 — Rhythmic Profile (one row per file)
    """
    CREATE TABLE IF NOT EXISTS rhythmic_profile (
        file_id  VARCHAR PRIMARY KEY REFERENCES files(file_id),
        bpm      DOUBLE
    );
    """,

    # Pattern type 2b — Rhythmic Element (one row per drum/bass element per file).
    # pattern_hash NULL for non-drum elements (bass, sub_bass).
    # classification_confidence + classification_method describe how we
    # identified this element (filename / track_name / channel_10 /
    # musical_analysis) — primarily meaningful for community_midi where the
    # classifier has to fight ambiguous track labeling.
    """
    CREATE TABLE IF NOT EXISTS rhythmic_element (
        file_id                              VARCHAR REFERENCES files(file_id),
        element_type                         VARCHAR,
        notes_per_bar                        DOUBLE,
        pattern_hash                         VARCHAR,
        syncopation                          DOUBLE,
        track_classification_confidence      DOUBLE,
        track_classification_method          VARCHAR,
        PRIMARY KEY (file_id, element_type)
    );
    """,

    # Pattern type 3 — Structural Template (one row per file)
    """
    CREATE TABLE IF NOT EXISTS structural_template (
        file_id              VARCHAR PRIMARY KEY REFERENCES files(file_id),
        total_bars           DOUBLE,
        total_duration_sec   DOUBLE,
        peak_position_pct    INTEGER,
        valley_position_pct  INTEGER,
        valley_depth         DOUBLE,
        sections_json        VARCHAR
    );
    """,

    # Pattern type 4 — Melodic Contour (source-restricted).
    # interval_pattern and rhythmic_pattern_hash are populated only when
    # source_type='owned'. The extractor enforces this at insert time so
    # community_midi files never produce rows here at all.
    """
    CREATE TABLE IF NOT EXISTS melodic_contour (
        file_id                VARCHAR REFERENCES files(file_id),
        phrase_idx             INTEGER,
        section                VARCHAR,
        phrase_length_bars     DOUBLE,
        contour_shape          VARCHAR,
        interval_pattern       VARCHAR,
        rhythmic_pattern_hash  VARCHAR,
        PRIMARY KEY (file_id, phrase_idx)
    );
    """,

    # Pattern type 5 — Production Pattern (owned + reference_remake only;
    # community_midi has no plugin chains to extract).
    """
    CREATE TABLE IF NOT EXISTS production_pattern (
        file_id                    VARCHAR PRIMARY KEY REFERENCES files(file_id),
        has_master_limiter         BOOLEAN,
        compression_coverage_pct   INTEGER,
        eq_coverage_pct            INTEGER,
        track_counts_json          VARCHAR,
        plugin_chains_json         VARCHAR,
        sidechain_routing_json     VARCHAR
    );
    """,

    # Pattern type 6 — Voice Leading (one row per chord-pair transition per file)
    """
    CREATE TABLE IF NOT EXISTS voice_leading (
        file_id         VARCHAR REFERENCES files(file_id),
        from_chord      VARCHAR,
        to_chord        VARCHAR,
        motion_pattern  VARCHAR,
        frequency       INTEGER,
        PRIMARY KEY (file_id, from_chord, to_chord, motion_pattern)
    );
    """,

    # Pattern type 7 — Transition Patterns (added Phase 2A.0 Step 2 addendum).
    # Forward-compatible for the future TRAX Remix product where producers
    # adaptively edit specific sections while preserving transitions to
    # adjacent sections. Section names match structural_template.sections_json
    # entries ("intro", "build_1", "drop", "breakdown", "main_drop", "outro").
    # notes_json holds any additional detected characteristics as a JSON
    # blob so the heuristics can evolve without schema migration.
    """
    CREATE TABLE IF NOT EXISTS transition_pattern (
        file_id                 VARCHAR REFERENCES files(file_id),
        transition_idx          INTEGER,
        from_section            VARCHAR,
        to_section              VARCHAR,
        transition_length_bars  DOUBLE,
        energy_delta            INTEGER,
        riser_present           BOOLEAN,
        drum_dropout_present    BOOLEAN,
        drum_roll_present       BOOLEAN,
        vocal_chop_present      BOOLEAN,
        filter_sweep_present    BOOLEAN,
        harmonic_motion         VARCHAR,
        notes_json              VARCHAR,
        PRIMARY KEY (file_id, transition_idx)
    );
    """,

    # Source attribution log (provenance, NOT pushed to knowledge_base JSON).
    # Always contains absolute file_path. Optional transcriber (community_midi)
    # and original_artist (reference_remake) parsed from filename/folder.
    """
    CREATE TABLE IF NOT EXISTS source_attribution (
        file_id           VARCHAR PRIMARY KEY REFERENCES files(file_id),
        attribution_text  VARCHAR,
        transcriber       VARCHAR,
        original_artist   VARCHAR
    );
    """,

    # Extraction run manifest — one row per extract.py invocation.
    """
    CREATE TABLE IF NOT EXISTS extraction_runs (
        run_id           VARCHAR PRIMARY KEY,
        started_at       TIMESTAMP,
        completed_at     TIMESTAMP,
        files_attempted  INTEGER,
        files_succeeded  INTEGER,
        files_failed     INTEGER,
        source_filter    VARCHAR,
        notes            VARCHAR
    );
    """,

    # ALS version selection audit log (Phase 2A.0 Step 2 second addendum).
    # One row per project folder, recording which .als was chosen and why.
    # Lets us audit "did the extractor pick the right canonical version".
    """
    CREATE TABLE IF NOT EXISTS als_version_selection (
        project_folder    VARCHAR PRIMARY KEY,
        selected_als      VARCHAR,
        selected_path     VARCHAR,
        version_detected  VARCHAR,
        candidates_count  INTEGER,
        reasoning         VARCHAR,
        warnings_json     VARCHAR,
        selected_at       TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """,
]


SCHEMA_INDEXES = [
    "CREATE INDEX IF NOT EXISTS idx_files_source_genre        ON files(source_type, genre_tag);",
    "CREATE INDEX IF NOT EXISTS idx_files_data_quality        ON files(data_quality);",
    "CREATE INDEX IF NOT EXISTS idx_harm_motion_modal         ON harmonic_motion(modal_color);",
    "CREATE INDEX IF NOT EXISTS idx_rhythm_bpm                ON rhythmic_profile(bpm);",
    "CREATE INDEX IF NOT EXISTS idx_rhythm_elem_type          ON rhythmic_element(element_type);",
    "CREATE INDEX IF NOT EXISTS idx_transition_section_pair   ON transition_pattern(from_section, to_section);",
]


# ── Connection helpers ───────────────────────────────────────────────────────

def connect(path: str | Path = DB_PATH, *, read_only: bool = False) -> duckdb.DuckDBPyConnection:
    """Open (or create) the extraction DuckDB. Ensures cache dir exists."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    return duckdb.connect(str(p), read_only=read_only)


def init_schema(conn: duckdb.DuckDBPyConnection) -> None:
    """Create all tables and indexes if missing. Safe to call repeatedly."""
    for ddl in SCHEMA_DDL:
        conn.execute(ddl)
    for idx in SCHEMA_INDEXES:
        conn.execute(idx)


def reset_schema(conn: duckdb.DuckDBPyConnection) -> None:
    """Drop and recreate all tables. Used by `extract.py --full`."""
    tables = [
        "als_version_selection",
        "transition_pattern", "voice_leading", "production_pattern", "melodic_contour",
        "structural_template", "rhythmic_element", "rhythmic_profile",
        "harmonic_motion", "source_attribution", "extraction_runs", "files",
    ]
    for t in tables:
        conn.execute(f"DROP TABLE IF EXISTS {t};")
    init_schema(conn)


def table_row_counts(conn: duckdb.DuckDBPyConnection) -> dict[str, int]:
    """Return a dict of table_name → row_count for verify/integrity output."""
    tables = [
        "files", "harmonic_motion", "rhythmic_profile", "rhythmic_element",
        "structural_template", "melodic_contour", "production_pattern",
        "voice_leading", "transition_pattern", "source_attribution",
        "extraction_runs", "als_version_selection",
    ]
    out = {}
    for t in tables:
        try:
            out[t] = conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        except duckdb.Error:
            out[t] = 0
    return out
