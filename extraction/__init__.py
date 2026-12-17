"""TRAX Doctor — Pattern Abstraction Extraction Pipeline (Phase 2A.0).

Reads source material from ~/trax-knowledge-source/ and produces a structured
JSON knowledge base shipped at knowledge_base/. Source-aware extraction rules
are enforced at the extractor level: melodic intervals are only ever stored
for `owned` material; reference remakes get contour shape only; community
MIDI never enters the melodic extraction code path at all.

Modules (populated in subsequent Step 2-5 commits):
  - extraction_db          DuckDB schema + connection helpers
  - metadata_extractor     Folder/filename → key, BPM, artist, genre tag, flags
  - als_extractor          .als → pattern rows (full or restricted by source_type)
  - midi_extractor         .mid → pattern rows (harmonic / rhythmic / structural only)
  - pattern_aggregator     DuckDB rows → per-genre statistical distributions
  - knowledge_base_writer  Aggregated stats → knowledge_base/ JSON files
  - extract                CLI orchestrator (--full / --source / --verify / --incremental)

This module is intentionally additive to als_parser and analyzer — the
runtime analysis path stays functional throughout Phase 2.
"""

__version__ = "0.1.0"
