"""Phase 2A.0 Step 5 — pattern aggregator.

Reads per-file rows from extraction.duckdb and produces statistical
aggregates grouped by genre_tag. Output is a nested dict ready for the
knowledge_base_writer to serialize as JSON.

Architecture decisions:
  - Primary grouping is by genre_tag (the bucketing key for the knowledge base).
  - source_type only matters for the legal architecture: melodic_contour
    interval_pattern data is owned-only, so the per-genre intervals file
    is built from a source_type='owned' subset.
  - Percentile statistics use linear interpolation. With N<3 files we emit
    'data_quality_notes': 'low_sample' so consumers know not to trust the
    p25/p50/p75 numbers — at Step 6 full extraction most genres will have
    plenty of samples to remove the flag.
"""

from __future__ import annotations

import json
import logging
import statistics
from collections import Counter, defaultdict
from datetime import datetime
from typing import Any, Iterable, Optional

logger = logging.getLogger(__name__)


# Genres we consider "primary" — these get full per-genre pattern files even
# when sample count is low. Anything else (e.g. 'unknown', '_pending') gets
# aggregated but consumers should treat with care.
LOW_SAMPLE_THRESHOLD = 3


# ── Percentile helpers ──────────────────────────────────────────────────────

def _percentiles(values: list[float]) -> dict[str, float] | None:
    """Return {'p25', 'p50', 'p75'} for a list of numeric values, or None if empty.
    With 1 value, all three percentiles equal that value. With 2, linear interp."""
    if not values:
        return None
    sv = sorted(v for v in values if v is not None)
    if not sv:
        return None
    if len(sv) == 1:
        v = sv[0]
        return {"p25": _round(v), "p50": _round(v), "p75": _round(v)}

    def _q(p: float) -> float:
        # Linear interpolation, same algorithm as numpy.percentile default.
        idx = (len(sv) - 1) * p
        lo = int(idx)
        hi = min(lo + 1, len(sv) - 1)
        frac = idx - lo
        return sv[lo] + (sv[hi] - sv[lo]) * frac
    return {"p25": _round(_q(0.25)), "p50": _round(_q(0.50)), "p75": _round(_q(0.75))}


def _round(v: float) -> float:
    if v is None:
        return None
    if isinstance(v, float) and (v != v):   # NaN guard
        return None
    return round(float(v), 4)


def _top_k(counter: Counter, k: int = 8) -> list[dict]:
    total = sum(counter.values()) or 1
    return [
        {"value": v, "count": c, "frequency": round(c / total, 4)}
        for v, c in counter.most_common(k)
    ]


# ── Per-pattern aggregators ─────────────────────────────────────────────────

def _aggregate_harmonic_motion(conn, genre_tag: str, file_ids: list[str]) -> dict:
    if not file_ids:
        return {}
    ph = _placeholders(file_ids)
    rows = conn.execute(
        f"""SELECT detected_key, key_signature_normalized, unique_chord_count,
                   max_chord_dominance, has_dominant_resolution, modal_color,
                   progressions_json
            FROM harmonic_motion WHERE file_id IN ({ph})""",
        file_ids,
    ).fetchall()

    if not rows:
        return {}

    unique_counts        = [r[2] for r in rows if r[2] is not None]
    max_dominance        = [r[3] for r in rows if r[3] is not None]
    minor_count          = sum(1 for r in rows if (r[1] or "").lower() == "minor")
    has_dom_resolution   = sum(1 for r in rows if r[4])

    key_counts: Counter   = Counter()
    modal_counts: Counter = Counter()
    progression_ngrams: Counter = Counter()
    section_assoc: dict[str, Counter] = defaultdict(Counter)

    for detected_key, _norm, _uc, _md, _hdr, modal, prog_json in rows:
        if detected_key:
            key_counts[detected_key] += 1
        if modal:
            modal_counts[modal] += 1
        if prog_json:
            try:
                payload = json.loads(prog_json)
            except json.JSONDecodeError:
                continue
            section_chords = payload.get("section_chords", []) or []
            # Build roman-numeral sequence for this file
            romans   = [sc.get("roman") for sc in section_chords if sc.get("roman")]
            sections = [sc.get("section") for sc in section_chords if sc.get("roman")]
            # Generate consecutive n-grams of size 3-4
            for n in (3, 4):
                for i in range(len(romans) - n + 1):
                    pat = "-".join(romans[i:i + n])
                    progression_ngrams[pat] += 1
                    # Tag each pattern with the section(s) it tends to appear in
                    for sec in sections[i:i + n]:
                        if sec:
                            section_assoc[pat][sec] += 1

    # Top common progressions with typical_sections
    common_progressions = []
    total_files = max(len(rows), 1)
    for pat, _cnt in progression_ngrams.most_common(12):
        secs = section_assoc.get(pat, Counter())
        top_secs = [s for s, _ in secs.most_common(3)]
        common_progressions.append({
            "pattern":           pat,
            "frequency":         round(progression_ngrams[pat] / total_files, 4),
            "typical_sections":  top_secs,
        })

    out = {
        "genre":              genre_tag,
        "sample_count":       len(rows),
        "last_updated":       _today(),
        "data_quality_notes": "low_sample" if len(rows) < LOW_SAMPLE_THRESHOLD else None,
        "common_progressions": common_progressions,
        "key_distribution": {
            "minor_keys_pct": round(minor_count / len(rows), 4) if rows else 0.0,
            "common_keys":    [k for k, _ in key_counts.most_common(5)],
        },
        "chord_variety_norm":      _percentiles(unique_counts),
        "stagnation_threshold_norm": _percentiles(max_dominance),
        "dominant_resolution_pct": round(has_dom_resolution / len(rows), 4),
        "modal_color_distribution": {
            m: round(c / sum(modal_counts.values()), 4)
            for m, c in modal_counts.most_common()
        } if modal_counts else {},
    }
    return out


def _aggregate_structural_template(conn, genre_tag: str, file_ids: list[str]) -> dict:
    if not file_ids:
        return {}
    ph = _placeholders(file_ids)
    rows = conn.execute(
        f"""SELECT total_bars, total_duration_sec, peak_position_pct,
                   valley_position_pct, valley_depth, sections_json
            FROM structural_template WHERE file_id IN ({ph})""",
        file_ids,
    ).fetchall()
    if not rows:
        return {}

    bars       = [r[0] for r in rows if r[0] is not None]
    durations  = [r[1] for r in rows if r[1] is not None]
    peak_pct   = [r[2] for r in rows if r[2] is not None]
    valley_pct = [r[3] for r in rows if r[3] is not None]
    valley_d   = [r[4] for r in rows if r[4] is not None]

    section_count_per_file: list[int] = []
    section_sequence_counts: Counter   = Counter()
    for _b, _d, _pp, _vp, _vd, sections_json in rows:
        if not sections_json:
            continue
        try:
            secs = json.loads(sections_json)
        except json.JSONDecodeError:
            continue
        labels = [s.get("label") for s in secs if s.get("label")]
        if labels:
            section_count_per_file.append(len(labels))
            section_sequence_counts[tuple(labels)] += 1

    common_section_sequences = []
    total = max(sum(section_sequence_counts.values()), 1)
    for seq, cnt in section_sequence_counts.most_common(6):
        common_section_sequences.append({
            "sequence":  list(seq),
            "frequency": round(cnt / total, 4),
        })

    return {
        "genre":              genre_tag,
        "sample_count":       len(rows),
        "last_updated":       _today(),
        "data_quality_notes": "low_sample" if len(rows) < LOW_SAMPLE_THRESHOLD else None,
        "duration_norm_sec":    _percentiles(durations),
        "total_bars_norm":      _percentiles(bars),
        "section_count_norm":   _percentiles(section_count_per_file),
        "peak_position_norm":   _percentiles(peak_pct),
        "valley_position_norm": _percentiles(valley_pct),
        "valley_depth_norm":    _percentiles(valley_d),
        "common_section_sequences": common_section_sequences,
    }


def _aggregate_rhythmic_profile(conn, genre_tag: str, file_ids: list[str]) -> dict:
    if not file_ids:
        return {}
    ph = _placeholders(file_ids)
    bpm_rows = conn.execute(
        f"SELECT bpm FROM rhythmic_profile WHERE file_id IN ({ph})", file_ids,
    ).fetchall()
    bpms = [r[0] for r in bpm_rows if r[0] is not None]

    elem_rows = conn.execute(
        f"""SELECT element_type, notes_per_bar, pattern_hash, syncopation,
                   track_classification_method
            FROM rhythmic_element WHERE file_id IN ({ph})""", file_ids,
    ).fetchall()

    per_element: dict[str, dict] = {}
    by_type: dict[str, list[tuple]] = defaultdict(list)
    for et, npb, ph_label, sync, method in elem_rows:
        by_type[et].append((npb, ph_label, sync, method))

    for elem_type, items in by_type.items():
        nps      = [npb for npb, _, _, _ in items if npb is not None]
        syncs    = [s   for _, _, s, _   in items if s   is not None]
        patterns = Counter(ph for _, ph, _, _ in items if ph)
        methods  = Counter(m  for _, _, _, m  in items if m)
        per_element[elem_type] = {
            "sample_count":       len(items),
            "notes_per_bar_norm": _percentiles(nps),
            "syncopation_norm":   _percentiles(syncs),
            "common_patterns":    [{"pattern": p, "frequency": round(c / len(items), 4)}
                                    for p, c in patterns.most_common(5)],
            "classification_method_distribution": {
                m: round(c / len(items), 4) for m, c in methods.most_common()
            } if methods else None,
        }

    return {
        "genre":              genre_tag,
        "sample_count":       len(bpm_rows),
        "last_updated":       _today(),
        "data_quality_notes": "low_sample" if len(bpm_rows) < LOW_SAMPLE_THRESHOLD else None,
        "bpm_norm":           _percentiles(bpms),
        "per_element":        per_element,
    }


def _aggregate_melodic_contour(conn, genre_tag: str, file_ids: list[str], *, owned_only: bool = False) -> dict:
    if not file_ids:
        return {}
    ph = _placeholders(file_ids)
    sql_filter = "interval_pattern IS NOT NULL" if owned_only else "TRUE"
    rows = conn.execute(
        f"""SELECT phrase_length_bars, contour_shape, section, interval_pattern, rhythmic_pattern_hash
            FROM melodic_contour
            WHERE file_id IN ({ph}) AND {sql_filter}""",
        file_ids,
    ).fetchall()
    if not rows:
        return {}

    phrase_lengths = [r[0] for r in rows if r[0] is not None]
    shape_counts   = Counter(r[1] for r in rows if r[1])
    section_assoc: dict[str, Counter] = defaultdict(Counter)
    for _pl, shape, section, _ip, _rh in rows:
        if shape and section:
            section_assoc[shape][section] += 1

    common_shapes = []
    total = sum(shape_counts.values()) or 1
    for shape, cnt in shape_counts.most_common(8):
        secs = section_assoc.get(shape, Counter())
        common_shapes.append({
            "shape":            shape,
            "frequency":        round(cnt / total, 4),
            "typical_sections": [s for s, _ in secs.most_common(3)],
        })

    out = {
        "genre":              genre_tag,
        "sample_count":       len(rows),
        "last_updated":       _today(),
        "data_quality_notes": "low_sample" if len(rows) < LOW_SAMPLE_THRESHOLD else None,
        "common_shapes":      common_shapes,
        "phrase_length_norm": _percentiles(phrase_lengths),
    }

    if owned_only:
        out["source"] = "owned_only"
        interval_counts = Counter(r[3] for r in rows if r[3])
        common_interval_patterns = []
        total_ip = sum(interval_counts.values()) or 1
        for pat, cnt in interval_counts.most_common(10):
            common_interval_patterns.append({
                "pattern":   pat[:120] + "…" if len(pat) > 120 else pat,
                "frequency": round(cnt / total_ip, 4),
            })
        out["common_interval_patterns"] = common_interval_patterns

    return out


def _aggregate_production_pattern(conn, genre_tag: str, file_ids: list[str]) -> dict:
    if not file_ids:
        return {}
    ph = _placeholders(file_ids)
    rows = conn.execute(
        f"""SELECT has_master_limiter, compression_coverage_pct, eq_coverage_pct,
                   track_counts_json, plugin_chains_json, sidechain_routing_json
            FROM production_pattern WHERE file_id IN ({ph})""", file_ids,
    ).fetchall()
    if not rows:
        return {}

    limiter_count = sum(1 for r in rows if r[0])
    comp_cov   = [r[1] for r in rows if r[1] is not None]
    eq_cov     = [r[2] for r in rows if r[2] is not None]
    track_counts_per_file: list[int] = []
    chains_by_cat: dict[str, Counter] = defaultdict(Counter)
    sidechain_count = 0

    for _hml, _c, _e, tc_json, ch_json, sc_json in rows:
        if tc_json:
            try:
                tc = json.loads(tc_json)
                track_counts_per_file.append(sum(tc.values()))
            except json.JSONDecodeError:
                pass
        if ch_json:
            try:
                chains = json.loads(ch_json)
                for cat, chain_list in chains.items():
                    for chain in chain_list:
                        if chain:
                            chains_by_cat[cat][tuple(chain)] += 1
            except json.JSONDecodeError:
                pass
        if sc_json:
            try:
                if json.loads(sc_json):
                    sidechain_count += 1
            except json.JSONDecodeError:
                pass

    common_plugin_chains: dict[str, list[dict]] = {}
    for cat, chain_counts in chains_by_cat.items():
        total = sum(chain_counts.values()) or 1
        common_plugin_chains[cat] = [
            {"chain": list(chain), "frequency": round(cnt / total, 4)}
            for chain, cnt in chain_counts.most_common(5)
        ]

    return {
        "genre":              genre_tag,
        "sample_count":       len(rows),
        "last_updated":       _today(),
        "data_quality_notes": "low_sample" if len(rows) < LOW_SAMPLE_THRESHOLD else None,
        "track_count_norm":          _percentiles(track_counts_per_file),
        "master_limiter_pct":        round(limiter_count / len(rows), 4),
        "compression_coverage_norm": _percentiles(comp_cov),
        "eq_coverage_norm":          _percentiles(eq_cov),
        "sidechain_present_pct":     round(sidechain_count / len(rows), 4),
        "common_plugin_chains":      common_plugin_chains,
    }


def _aggregate_voice_leading(conn, genre_tag: str, file_ids: list[str]) -> dict:
    if not file_ids:
        return {}
    ph = _placeholders(file_ids)
    rows = conn.execute(
        f"""SELECT from_chord, to_chord, motion_pattern, frequency
            FROM voice_leading WHERE file_id IN ({ph})""", file_ids,
    ).fetchall()
    if not rows:
        return {}

    motion_counts: Counter = Counter()
    transition_counts: dict[tuple, int] = defaultdict(int)
    for fc, tc, mp, freq in rows:
        if mp:
            motion_counts[mp] += freq or 1
        if fc and tc and mp:
            transition_counts[(fc, tc, mp)] += freq or 1

    total = sum(motion_counts.values()) or 1
    common_motions = {m: round(c / total, 4) for m, c in motion_counts.most_common()}

    common_transitions = []
    transition_total = sum(transition_counts.values()) or 1
    for (fc, tc, mp), cnt in sorted(transition_counts.items(), key=lambda x: -x[1])[:12]:
        common_transitions.append({
            "from":      fc,
            "to":        tc,
            "motion":    mp,
            "frequency": round(cnt / transition_total, 4),
        })

    n_files = len(set(_fetch_distinct_file_ids(conn, "voice_leading", file_ids)))
    return {
        "genre":              genre_tag,
        "sample_count":       n_files,
        "last_updated":       _today(),
        "data_quality_notes": "low_sample" if n_files < LOW_SAMPLE_THRESHOLD else None,
        "common_motions":     common_motions,
        "common_transitions": common_transitions,
    }


def _aggregate_transition_pattern(conn, genre_tag: str, file_ids: list[str]) -> dict:
    if not file_ids:
        return {}
    ph = _placeholders(file_ids)
    rows = conn.execute(
        f"""SELECT from_section, to_section, transition_length_bars, energy_delta,
                   riser_present, drum_dropout_present, drum_roll_present,
                   vocal_chop_present, filter_sweep_present
            FROM transition_pattern WHERE file_id IN ({ph})""", file_ids,
    ).fetchall()
    if not rows:
        return {}

    by_pair: dict[tuple, list] = defaultdict(list)
    for r in rows:
        fs, ts = r[0], r[1]
        if fs and ts:
            by_pair[(fs, ts)].append(r)

    by_section_pair: dict[str, dict] = {}
    for (fs, ts), items in by_pair.items():
        lengths      = [r[2] for r in items if r[2] is not None]
        energy       = [r[3] for r in items if r[3] is not None]
        riser_n      = sum(1 for r in items if r[4])
        dropout_n    = sum(1 for r in items if r[5])
        roll_n       = sum(1 for r in items if r[6])
        vchop_n      = sum(1 for r in items if r[7])
        filter_n     = sum(1 for r in items if r[8])
        n = len(items)
        by_section_pair[f"{fs}->{ts}"] = {
            "sample_count":             n,
            "transition_length_norm":   _percentiles(lengths),
            "energy_delta_norm":        _percentiles(energy),
            "riser_pct":                round(riser_n   / n, 4),
            "drum_dropout_pct":         round(dropout_n / n, 4),
            "drum_roll_pct":            round(roll_n    / n, 4),
            "vocal_chop_pct":           round(vchop_n   / n, 4),
            "filter_sweep_pct":         round(filter_n  / n, 4),
        }

    n_files = len(set(_fetch_distinct_file_ids(conn, "transition_pattern", file_ids)))
    return {
        "genre":              genre_tag,
        "sample_count":       n_files,
        "last_updated":       _today(),
        "data_quality_notes": "low_sample" if n_files < LOW_SAMPLE_THRESHOLD else None,
        "total_transitions":  len(rows),
        "by_section_pair":    by_section_pair,
    }


# ── Cross-genre aggregators ─────────────────────────────────────────────────

def _aggregate_universal_chord_progressions(conn) -> dict:
    """Progressions appearing in 3+ distinct genres."""
    rows = conn.execute(
        """SELECT f.genre_tag, hm.progressions_json
           FROM harmonic_motion hm JOIN files f USING(file_id)
           WHERE f.genre_tag IS NOT NULL AND hm.progressions_json IS NOT NULL"""
    ).fetchall()

    progression_to_genres: dict[str, set] = defaultdict(set)
    progression_total_count: Counter = Counter()
    for genre, prog_json in rows:
        try:
            payload = json.loads(prog_json)
        except json.JSONDecodeError:
            continue
        section_chords = payload.get("section_chords", []) or []
        romans = [sc.get("roman") for sc in section_chords if sc.get("roman")]
        seen_in_file: set[str] = set()
        for n in (3, 4):
            for i in range(len(romans) - n + 1):
                pat = "-".join(romans[i:i + n])
                seen_in_file.add(pat)
        for pat in seen_in_file:
            progression_to_genres[pat].add(genre)
            progression_total_count[pat] += 1

    universal = []
    for pat, genres in progression_to_genres.items():
        if len(genres) >= 3:
            universal.append({
                "pattern":          pat,
                "genres_present":   sorted(genres),
                "genre_count":      len(genres),
                "total_occurrences": progression_total_count[pat],
            })
    universal.sort(key=lambda x: (-x["genre_count"], -x["total_occurrences"]))

    return {
        "last_updated":         _today(),
        "qualifying_threshold": "appears_in_3_plus_genres",
        "universal_count":      len(universal),
        "universal_progressions": universal[:50],
    }


def _aggregate_era_signatures(conn) -> dict:
    """Bucket community_midi by file_modified year and aggregate harmonic patterns."""
    rows = conn.execute(
        """SELECT f.file_id, f.file_modified, hm.detected_key, hm.modal_color,
                  hm.unique_chord_count, hm.progressions_json
           FROM files f LEFT JOIN harmonic_motion hm USING(file_id)
           WHERE f.source_type = 'community_midi'"""
    ).fetchall()

    if not rows:
        return {"note": "no community_midi files in this extraction"}

    eras = {
        "early_2000s":   [],   # 2000-2004
        "mid_2000s":     [],   # 2005-2007
        "late_2000s":    [],   # 2008-2009
        "post_2010":     [],
    }
    for fid, modified, key, modal, uc, prog in rows:
        if modified is None:
            continue
        year = modified.year if hasattr(modified, "year") else int(str(modified)[:4])
        if 2000 <= year <= 2004:
            era = "early_2000s"
        elif 2005 <= year <= 2007:
            era = "mid_2000s"
        elif 2008 <= year <= 2009:
            era = "late_2000s"
        else:
            era = "post_2010"
        eras[era].append((fid, year, key, modal, uc, prog))

    out_eras = {}
    for era, items in eras.items():
        if not items:
            continue
        keys     = Counter(it[2] for it in items if it[2])
        modals   = Counter(it[3] for it in items if it[3])
        ucs      = [it[4] for it in items if it[4] is not None]
        out_eras[era] = {
            "sample_count":       len(items),
            "year_range":         [min(it[1] for it in items), max(it[1] for it in items)],
            "common_keys":        [k for k, _ in keys.most_common(5)],
            "modal_distribution": {m: round(c / sum(modals.values()), 4)
                                    for m, c in modals.most_common()} if modals else {},
            "chord_variety_norm": _percentiles(ucs),
        }

    return {
        "last_updated":  _today(),
        "source_filter": "community_midi only",
        "eras":          out_eras,
    }


# ── Source attribution ──────────────────────────────────────────────────────

def _aggregate_owned_inventory(conn) -> dict:
    rows = conn.execute(
        """SELECT file_id, file_path, genre_tag, genre_confidence,
                  data_quality, issue_flags, file_modified
           FROM files WHERE source_type='owned' ORDER BY file_path"""
    ).fetchall()
    items = [{
        "file_id":          r[0],
        "file_path":        r[1],
        "detected_genre":   r[2],
        "genre_confidence": r[3],
        "data_quality":     r[4],
        "issue_flags":      json.loads(r[5]) if r[5] else None,
        "modified":         r[6].isoformat() if r[6] else None,
    } for r in rows]

    genre_dist = Counter(it["detected_genre"] for it in items)
    return {
        "last_updated":         _today(),
        "source_type":          "owned",
        "total_files":          len(items),
        "genre_distribution":   {g: c for g, c in genre_dist.most_common()},
        "files":                items,
    }


def _aggregate_reference_inventory(conn) -> dict:
    rows = conn.execute(
        """SELECT files.file_id, files.file_path, files.genre_tag, files.bucket_origin,
                  files.data_quality, files.issue_flags, files.file_modified,
                  sa.original_artist, sa.attribution_text
           FROM files LEFT JOIN source_attribution sa USING(file_id)
           WHERE files.source_type='reference_remake' ORDER BY files.file_path"""
    ).fetchall()
    items = [{
        "file_id":         r[0],
        "file_path":       r[1],
        "genre_tag":       r[2],
        "bucket_origin":   r[3],
        "data_quality":    r[4],
        "issue_flags":     json.loads(r[5]) if r[5] else None,
        "modified":        r[6].isoformat() if r[6] else None,
        "original_artist": r[7],
        "attribution":     r[8],
    } for r in rows]

    bucket_dist = Counter(it["bucket_origin"] for it in items if it["bucket_origin"])
    return {
        "last_updated":          _today(),
        "source_type":           "reference_remake",
        "total_files":           len(items),
        "bucket_distribution":   {b: c for b, c in bucket_dist.most_common()},
        "files":                 items,
    }


def _aggregate_midi_archive_inventory(conn) -> dict:
    rows = conn.execute(
        """SELECT files.file_id, files.file_path, files.midi_type, files.midi_completeness,
                  files.data_quality, files.file_modified, sa.transcriber
           FROM files LEFT JOIN source_attribution sa USING(file_id)
           WHERE files.source_type='community_midi' ORDER BY files.file_path"""
    ).fetchall()

    if not rows:
        return {
            "last_updated":  _today(),
            "source_type":   "community_midi",
            "total_files":   0,
            "note":          "no community_midi files in this extraction",
        }

    midi_type_dist  = Counter(r[2] for r in rows if r[2])
    completeness    = Counter(r[3] for r in rows if r[3])
    transcribers    = Counter(r[6] for r in rows if r[6])
    years = [r[5].year for r in rows if r[5] and hasattr(r[5], "year")]

    return {
        "last_updated":           _today(),
        "source_type":            "community_midi",
        "total_files":            len(rows),
        "midi_type_distribution": dict(midi_type_dist.most_common()),
        "completeness_distribution": dict(completeness.most_common()),
        "transcriber_distribution":  dict(transcribers.most_common(20)),
        "year_range":             [min(years), max(years)] if years else None,
        "unique_transcribers":    len(transcribers),
    }


# ── Public entry point ──────────────────────────────────────────────────────

def aggregate_all(conn) -> dict:
    """Master aggregator. Returns a dict with the following top-level keys:
      - by_genre: {genre_tag: {pattern_type: aggregated_dict}}
      - cross_genre: {universal_chord_progressions: {...}, era_signatures: {...}}
      - source_attribution: {owned_inventory: {...}, reference_inventory: {...},
                              midi_archive_inventory: {...}}
      - meta: {generated_at, total_files, genres_present}
    """
    file_rows = conn.execute(
        "SELECT file_id, source_type, genre_tag FROM files WHERE genre_tag IS NOT NULL"
    ).fetchall()

    files_by_genre: dict[str, list[str]]              = defaultdict(list)
    files_by_genre_owned: dict[str, list[str]]        = defaultdict(list)
    for file_id, source_type, genre_tag in file_rows:
        files_by_genre[genre_tag].append(file_id)
        if source_type == "owned":
            files_by_genre_owned[genre_tag].append(file_id)

    by_genre: dict[str, dict] = {}
    for genre, file_ids in files_by_genre.items():
        per_genre = {}
        per_genre["harmonic_motion"]     = _aggregate_harmonic_motion(conn, genre, file_ids)
        per_genre["structural_template"] = _aggregate_structural_template(conn, genre, file_ids)
        per_genre["rhythmic_profile"]    = _aggregate_rhythmic_profile(conn, genre, file_ids)
        per_genre["melodic_contour"]     = _aggregate_melodic_contour(conn, genre, file_ids, owned_only=False)
        per_genre["production_pattern"]  = _aggregate_production_pattern(conn, genre, file_ids)
        per_genre["voice_leading"]       = _aggregate_voice_leading(conn, genre, file_ids)
        per_genre["transition_pattern"]  = _aggregate_transition_pattern(conn, genre, file_ids)
        owned_ids = files_by_genre_owned.get(genre, [])
        if owned_ids:
            per_genre["melodic_contour_intervals"] = _aggregate_melodic_contour(
                conn, genre, owned_ids, owned_only=True)
        # Drop empty pattern entries (no rows in the corresponding table)
        per_genre = {k: v for k, v in per_genre.items() if v}
        by_genre[genre] = per_genre

    cross_genre = {
        "universal_chord_progressions": _aggregate_universal_chord_progressions(conn),
        "era_signatures":               _aggregate_era_signatures(conn),
    }

    source_attribution = {
        "owned_inventory":         _aggregate_owned_inventory(conn),
        "reference_inventory":     _aggregate_reference_inventory(conn),
        "midi_archive_inventory":  _aggregate_midi_archive_inventory(conn),
    }

    return {
        "by_genre":            by_genre,
        "cross_genre":         cross_genre,
        "source_attribution":  source_attribution,
        "meta": {
            "generated_at":   datetime.utcnow().isoformat(timespec="seconds") + "Z",
            "total_files":    len(file_rows),
            "genres_present": sorted(files_by_genre.keys()),
            "schema_version": "0.1.2",
        },
    }


# ── Small helpers ───────────────────────────────────────────────────────────

def _placeholders(items: list) -> str:
    return ",".join("?" for _ in items)


def _today() -> str:
    return datetime.utcnow().date().isoformat()


def _fetch_distinct_file_ids(conn, table: str, file_ids: list[str]) -> list[str]:
    ph = _placeholders(file_ids)
    return [r[0] for r in conn.execute(
        f"SELECT DISTINCT file_id FROM {table} WHERE file_id IN ({ph})", file_ids,
    ).fetchall()]
