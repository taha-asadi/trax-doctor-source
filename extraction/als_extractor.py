"""ALS file pattern extractor — Phase 2A.0 Step 3a.

Pipeline:
  1. select_canonical_als → pick canonical .als from a project folder
  2. extract_metadata     → folder/filename parse for source_type, genre, etc.
  3. parse_als            → existing Phase 1 parser (now with Phase 2 extensions)
  4. For each pattern type allowed by SOURCE_RULES[source_type], run the
     corresponding extraction function
  5. Write all rows atomically (single DB transaction per file)
  6. Log to extraction_runs

Best-effort per pattern: if one extraction function fails, log to
extraction_runs.notes and mark files.data_quality='partial', but continue
with the other extraction functions.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import traceback
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from als_parser import parse_als, ProjectData, TrackInfo, NoteEvent, AutomationPoint
from extraction.classifiers import roman_numeral as rn
from extraction.classifiers import contour_shape as cs
from extraction.classifiers import phrase_detector as pd
from extraction.classifiers import drum_pattern as dp
from extraction.classifiers import voice_leading as vl
from extraction.metadata_extractor import SOURCE_RULES, FileMetadata, extract_metadata
from extraction.version_selector import VersionSelection, select_canonical_als


logger = logging.getLogger(__name__)


# ── Result type ───────────────────────────────────────────────────────────────

@dataclass
class FileExtractionResult:
    file_id:          str
    status:           str           # "ok" | "partial" | "error" | "no_canonical_als"
    file_path:        Optional[str] = None
    source_type:      Optional[str] = None
    genre_tag:        Optional[str] = None
    bucket_origin:    Optional[str] = None
    error_message:    Optional[str] = None
    extraction_notes: list[str]     = None

    def __post_init__(self):
        if self.extraction_notes is None:
            self.extraction_notes = []


# ── File ID hashing ───────────────────────────────────────────────────────────

def _file_id(path: str | Path) -> str:
    """Stable ID derived from absolute path — same .als always gets same file_id
    across runs, so re-extraction overwrites existing rows in DuckDB."""
    return hashlib.sha1(str(Path(path).resolve()).encode("utf-8")).hexdigest()[:16]


# ── Pattern extractors ────────────────────────────────────────────────────────

_PITCH_NAMES = ["C","C#","D","D#","E","F","F#","G","G#","A","A#","B"]


def _extract_harmonic_motion(data: ProjectData, file_id: str) -> Optional[dict]:
    """One row for harmonic_motion table."""
    sec_chords = data.harmonic_journey.get("section_chords", []) if data.harmonic_journey else []
    raw_pcs = {p % 12 for p in data.raw_note_pool}

    # Map the section progression to roman numerals — Phase 1 already gives us
    # one chord per section; that's coarser than per-clip but musically
    # meaningful (most trance arrangements have stable per-section harmony).
    key_pc = _PITCH_NAMES.index(data.estimated_key) if data.estimated_key in _PITCH_NAMES else -1
    if key_pc < 0:
        return None

    chord_seq:    list[str] = []
    progressions: list[dict] = []
    chord_counts = Counter()

    for sec in sec_chords:
        ch = sec.get("chord")
        if ch:
            chord_seq.append(ch)
            chord_counts[ch] += 1
            progressions.append({
                "section":    sec.get("label"),
                "start_bar":  sec.get("start_bar"),
                "end_bar":    sec.get("end_bar"),
                "chord":      ch,
                "roman":      rn.chord_to_roman(ch, key_pc, data.estimated_scale),
            })

    # Also include the per-track time-ordered progression (richer than section
    # dominants — captures transitions within a section). Time-ordered means
    # we walk all melodic tracks' chord_progression and dedupe adjacent dupes
    # within each track.
    track_progressions: list[dict] = []
    for t in data.tracks:
        if not t.chord_progression or t.category in ("drums", "fx", "return", "group"):
            continue
        dedup: list[tuple[float, str]] = []
        for cs_beats, ch in t.chord_progression:
            if not dedup or dedup[-1][1] != ch:
                dedup.append((cs_beats, ch))
        if dedup:
            track_progressions.append({
                "track":      t.name,
                "category":   t.category,
                "events":     [{"start_beats": s, "chord": c} for s, c in dedup[:32]],
            })

    unique_chords  = len(chord_counts)
    total_seq      = sum(chord_counts.values())
    max_dominance  = (chord_counts.most_common(1)[0][1] / total_seq) if total_seq else 0.0

    roman_seq = [p["roman"] for p in progressions if p["roman"]]
    has_dom_resolution = rn.detect_dominant_resolution(roman_seq)

    modal = rn.modal_color(key_pc, data.estimated_scale, raw_pcs)

    return {
        "file_id":                  file_id,
        "detected_key":             f"{data.estimated_key} {data.estimated_scale}",
        "key_signature_normalized": data.estimated_scale.lower(),
        "key_confidence":           None,    # not surfaced by als_parser; reserved
        "unique_chord_count":       unique_chords,
        "max_chord_dominance":      round(max_dominance, 4),
        "has_dominant_resolution":  has_dom_resolution,
        "modal_color":              modal,
        "progressions_json":        json.dumps({
            "section_chords":     progressions,
            "track_progressions": track_progressions,
        }),
    }


def _extract_rhythmic_profile(data: ProjectData, file_id: str) -> tuple[dict, list[dict]]:
    """rhythmic_profile (1 row) + rhythmic_element (N rows)."""
    profile_row = {"file_id": file_id, "bpm": data.bpm}

    bpb = max(data.time_signature_numerator, 1)
    drum_tracks = [t for t in data.tracks if t.category == "drums" and not t.is_muted and t.midi_notes]
    bass_tracks = [t for t in data.tracks if t.category == "bass"  and not t.is_muted and t.midi_notes]

    element_rows: list[dict] = []

    # Per-element classification across all drum tracks pooled together
    if drum_tracks:
        all_pitches = []
        all_times   = []
        for t in drum_tracks:
            for n in t.midi_notes:
                all_pitches.append(n.pitch)
                all_times.append(n.start_beats)
        for element_name, pitch_set in dp.ELEMENT_PITCH_SETS.items():
            element_times = [t for p, t in zip(all_pitches, all_times) if p in pitch_set]
            if not element_times:
                continue
            bins = dp.quantize_to_bar_grid(element_times, bpb)
            element_rows.append({
                "file_id":       file_id,
                "element_type":  element_name,
                "notes_per_bar": round(len(element_times) / max(data.arrangement_length_bars, 1), 2),
                "pattern_hash":  dp.classify_drum_pattern(bins),
                "syncopation":   _syncopation_from_times(element_times, bpb),
                "track_classification_confidence": None,
                "track_classification_method":     None,
            })

    # Bass: pattern_hash NULL per schema; use the track's PatternAnalysis-derived sync score
    if bass_tracks:
        bass_pitches: list[int] = []
        bass_times:   list[float] = []
        for t in bass_tracks:
            for n in t.midi_notes:
                bass_pitches.append(n.pitch)
                bass_times.append(n.start_beats)
        if bass_times:
            bass_lo = min(bass_pitches) if bass_pitches else 0
            is_sub = bass_lo <= 36   # below C2 → sub_bass
            element_rows.append({
                "file_id":       file_id,
                "element_type":  "sub_bass" if is_sub else "bass",
                "notes_per_bar": round(len(bass_times) / max(data.arrangement_length_bars, 1), 2),
                "pattern_hash":  None,
                "syncopation":   _syncopation_from_times(bass_times, bpb),
                "track_classification_confidence": None,
                "track_classification_method":     None,
            })

    return profile_row, element_rows


def _syncopation_from_times(times: list[float], bpb: int) -> float:
    """Fraction of onsets that don't land on a quarter-note beat."""
    if not times:
        return 0.0
    on_beat = sum(1 for t in times if (t % 1.0) < 0.06 or (t % 1.0) > 0.94)
    return round(1.0 - on_beat / len(times), 4)


def _extract_structural_template(data: ProjectData, file_id: str) -> Optional[dict]:
    sections = [{
        "label":       s.get("label"),
        "start_bar":   s.get("start_bar"),
        "end_bar":     s.get("end_bar"),
        "length_bars": s.get("length_bars"),
    } for s in (_sections_from_data(data))]
    if not sections:
        return None

    tension_segments = (data.tension_map or {}).get("segments", [])
    if not tension_segments:
        peak_pct = valley_pct = 0
        valley_depth = 0.0
    else:
        peak_bar   = max(tension_segments, key=lambda s: s.get("tension", 0)).get("bar", 0)
        valley_bar = min(tension_segments, key=lambda s: s.get("tension", 0)).get("bar", 0)
        peak_pct   = int(round(peak_bar   / max(data.arrangement_length_bars, 1) * 100))
        valley_pct = int(round(valley_bar / max(data.arrangement_length_bars, 1) * 100))
        peak_tension   = max(s.get("tension", 0) for s in tension_segments)
        valley_tension = min(s.get("tension", 0) for s in tension_segments)
        valley_depth   = round(peak_tension - valley_tension, 2)

    duration_sec = (data.arrangement_length_bars * data.time_signature_numerator) / max(data.bpm, 1.0) * 60.0

    return {
        "file_id":              file_id,
        "total_bars":           data.arrangement_length_bars,
        "total_duration_sec":   round(duration_sec, 1),
        "peak_position_pct":    peak_pct,
        "valley_position_pct":  valley_pct,
        "valley_depth":         valley_depth,
        "sections_json":        json.dumps(sections),
    }


def _sections_from_data(data: ProjectData) -> list[dict]:
    """Re-derive sections from harmonic_journey.section_chords (which we know
    is populated whenever Phase 1 detected sections). Falls back to an empty
    list when no sections exist."""
    return (data.harmonic_journey or {}).get("section_chords", []) or []


def _extract_melodic_contour(data: ProjectData, file_id: str, source_type: str) -> list[dict]:
    """Per-phrase contour rows. interval_pattern + rhythmic_pattern_hash
    populated only when SOURCE_RULES[source_type]["melodic_contour"] == "full"
    (currently: owned + nitonia_template). reference_remake = "shape_only"
    leaves both NULL. community_midi is handled by midi_extractor."""
    bpb = max(data.time_signature_numerator, 1)
    sections = [(s["start_bar"] * bpb, s["end_bar"] * bpb, s.get("label"))
                for s in _sections_from_data(data)
                if s.get("start_bar") is not None and s.get("end_bar") is not None]

    lead_tracks = [t for t in data.tracks
                   if t.category in ("lead", "breakdown") and not t.is_muted and t.midi_notes]

    # Path C-aware: read the field allowlist for this source_type and emit
    # interval/rhythmic_hash only when set to "full".
    allowlist = SOURCE_RULES.get(source_type, {}).get("melodic_contour")

    rows: list[dict] = []
    phrase_idx_global = 0
    for t in lead_tracks:
        phrases = pd.detect_phrases(
            t.midi_notes,
            beats_per_bar=bpb,
            gap_threshold_bars=1.0,
            section_boundaries=sections,
        )
        for ph in phrases:
            intervals = cs.intervals_from_notes(ph.notes)
            shape = cs.classify_contour(intervals)
            length_bars = round((ph.end_beats - ph.start_beats) / bpb, 2)
            row = {
                "file_id":              file_id,
                "phrase_idx":           phrase_idx_global,
                "section":              ph.section,
                "phrase_length_bars":   length_bars,
                "contour_shape":        shape,
                "interval_pattern":     None,
                "rhythmic_pattern_hash": None,
            }
            if allowlist == "full":
                row["interval_pattern"]      = cs.interval_pattern_str(intervals)
                row["rhythmic_pattern_hash"] = cs.rhythmic_pattern_hash(ph.notes)
            rows.append(row)
            phrase_idx_global += 1
    return rows


def _extract_production_pattern(data: ProjectData, file_id: str) -> Optional[dict]:
    track_counts = Counter()
    for t in data.tracks:
        if t.category not in ("return", "group"):
            track_counts[t.category] += 1

    # Plugin chains by group/track — we surface category-level chains so the
    # aggregator can compare "what plugins do trance projects put on a kick"
    plugin_chains: dict[str, list[list[str]]] = {}
    for t in data.tracks:
        if not t.plugins or t.category in ("return", "group"):
            continue
        chain = [p.name for p in t.plugins if p.is_active]
        if chain:
            plugin_chains.setdefault(t.category, []).append(chain)

    # Sidechain routing — keyword proxy until DeviceChain routing XML is
    # extracted (Phase 2.5)
    sidechain: list[dict] = []
    for t in data.tracks:
        if t.category not in ("bass", "pad"):
            continue
        for p in t.plugins:
            n = p.name.lower()
            if any(k in n for k in ("lfotool", "sidechain", "kickstart", "duck", "shaperbox")):
                sidechain.append({"target_track": t.name, "target_category": t.category, "via_plugin": p.name})
                break

    eligible = [t for t in data.tracks if t.category not in ("return", "group")]
    cmp_cov = int(round(sum(1 for t in eligible if t.has_compressor) / max(len(eligible), 1) * 100))
    eq_cov  = int(round(sum(1 for t in eligible if t.has_eq)         / max(len(eligible), 1) * 100))
    has_limiter = any(t.has_limiter for t in data.tracks)

    return {
        "file_id":                  file_id,
        "has_master_limiter":       has_limiter,
        "compression_coverage_pct": cmp_cov,
        "eq_coverage_pct":          eq_cov,
        "track_counts_json":        json.dumps(dict(track_counts)),
        "plugin_chains_json":       json.dumps(plugin_chains),
        "sidechain_routing_json":   json.dumps(sidechain),
    }


def _extract_voice_leading(data: ProjectData, file_id: str) -> list[dict]:
    """Aggregate (from_chord, to_chord, motion_pattern) → frequency across all
    melodic tracks' time-ordered chord progressions."""
    pair_counts: Counter = Counter()
    for t in data.tracks:
        if not t.chord_progression or t.category in ("drums", "fx", "return", "group"):
            continue
        # dedupe adjacent dupes within a track first
        prog = []
        for _, ch in t.chord_progression:
            if not prog or prog[-1] != ch:
                prog.append(ch)
        for a, b in zip(prog, prog[1:]):
            pair_counts[(a, b)] += 1

    rows: list[dict] = []
    for (a, b), freq in pair_counts.items():
        motion = vl.classify_voice_leading(a, b)
        rows.append({
            "file_id":         file_id,
            "from_chord":      a,
            "to_chord":        b,
            "motion_pattern":  motion,
            "frequency":       freq,
        })
    return rows


def _extract_transition_pattern(data: ProjectData, file_id: str) -> list[dict]:
    """v1 transition heuristic, with the Step 3 refinements:
      - filter_sweep_present: filter-param automation within ±2 bars of boundary
      - drum_roll_present: drum note density in last 2 bars > 2x section avg
      - vocal_chop_present: any vocal track has clips < 1 bar OR > 4 clips in transition window
    """
    sections = _sections_from_data(data)
    if len(sections) < 2:
        return []
    bpb = max(data.time_signature_numerator, 1)
    WINDOW_BARS = 4.0

    def filter_automation_in_window(start_bar: float, end_bar: float) -> bool:
        """True if any track has filter-related automation events in window."""
        sb = start_bar * bpb
        eb = end_bar * bpb
        for t in data.tracks:
            for a in t.automation:
                if sb <= a.time_beats <= eb:
                    pn = a.param_name.lower()
                    if any(k in pn for k in ("filter.cutoff", "filter.frequency",
                                              "filter.resonance", "cutoff", "frequency",
                                              "resonance")):
                        return True
        return False

    def drum_density(start_bar: float, end_bar: float) -> float:
        """Notes per bar across drum tracks in the window."""
        sb = start_bar * bpb
        eb = end_bar * bpb
        span_bars = max(end_bar - start_bar, 0.01)
        n = 0
        for t in data.tracks:
            if t.category != "drums":
                continue
            for note in t.midi_notes:
                if sb <= note.start_beats < eb:
                    n += 1
        return n / span_bars

    def active_in_window(start_bar: float, end_bar: float, category: str | None = None) -> int:
        sb = start_bar * bpb
        eb = end_bar * bpb
        cnt = 0
        for t in data.tracks:
            if category and t.category != category:
                continue
            for cs_, ce_ in (t.clip_intervals or []):
                if cs_ < eb and ce_ > sb:
                    cnt += 1
                    break
        return cnt

    transitions: list[dict] = []
    for i in range(len(sections) - 1):
        from_sec = sections[i]
        to_sec   = sections[i + 1]
        boundary_bar = to_sec.get("start_bar", from_sec.get("end_bar", 0))
        win_start = max(0, boundary_bar - WINDOW_BARS)
        win_end   = boundary_bar

        # riser_present: FX/breakdown track ACTIVE in window OR volume automation rising
        riser = (active_in_window(win_start, win_end, "fx") > 0
                 or active_in_window(win_start, win_end, "breakdown") > 0)

        # drum_dropout_present: drums absent in window but present in middle of from_section
        from_start = from_sec.get("start_bar", 0)
        from_end   = from_sec.get("end_bar", from_start + 1)
        mid_start  = max(from_start, (from_start + from_end) / 2 - 2)
        mid_end    = min(from_end,   (from_start + from_end) / 2 + 2)
        drum_win   = active_in_window(win_start, win_end, "drums")
        drum_mid   = active_in_window(mid_start, mid_end, "drums")
        drum_dropout = drum_win < max(1, drum_mid * 0.5)

        # drum_roll_present: drum density > 2x section avg in last 2 bars
        section_avg_density = drum_density(from_start, from_end)
        last_2_density = drum_density(max(from_start, boundary_bar - 2), boundary_bar)
        drum_roll = (section_avg_density > 0 and last_2_density > 2.0 * section_avg_density)

        # vocal_chop_present: vocal track has clips < 1 bar OR > 4 clips in transition area
        win_s_beats = win_start * bpb
        win_e_beats = win_end   * bpb
        vocal_chop = False
        for t in data.tracks:
            if t.category != "vocals":
                continue
            clips_in_win = [(cs_, ce_) for cs_, ce_ in (t.clip_intervals or [])
                            if cs_ >= win_s_beats and ce_ <= win_e_beats]
            if len(clips_in_win) > 4:
                vocal_chop = True
                break
            for cs_, ce_ in clips_in_win:
                if 0 < (ce_ - cs_) < bpb:   # clip < 1 bar
                    vocal_chop = True
                    break
            if vocal_chop:
                break

        # filter_sweep_present: filter-param automation within ±2 bars of boundary
        filter_sweep = filter_automation_in_window(boundary_bar - 2, boundary_bar + 2)

        from_active = active_in_window(from_start, from_end)
        to_active   = active_in_window(to_sec.get("start_bar", 0), to_sec.get("end_bar", 0))
        denom = max(from_active, to_active, 1)
        energy_delta = int(round((to_active - from_active) / denom * 10))

        from_chord = from_sec.get("chord")
        to_chord   = to_sec.get("chord")
        harmonic_motion = f"{from_chord}_to_{to_chord}" if (from_chord and to_chord) else None

        transitions.append({
            "file_id":                file_id,
            "transition_idx":         i,
            "from_section":           from_sec.get("label"),
            "to_section":             to_sec.get("label"),
            "transition_length_bars": WINDOW_BARS,
            "energy_delta":           energy_delta,
            "riser_present":          riser,
            "drum_dropout_present":   drum_dropout,
            "drum_roll_present":      drum_roll,
            "vocal_chop_present":     vocal_chop,
            "filter_sweep_present":   filter_sweep,
            "harmonic_motion":        harmonic_motion,
            "notes_json":             None,
        })

    return transitions


# ── DB write helpers ─────────────────────────────────────────────────────────

def _insert_files_row(conn, *, file_id: str, md: FileMetadata, file_path: Path) -> None:
    stat = file_path.stat()
    conn.execute(
        """INSERT OR REPLACE INTO files
           (file_id, source_type, genre_tag, genre_confidence, bucket_origin, file_path,
            file_size, file_modified, data_quality, issue_flags, midi_type, midi_completeness)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, NULL)""",
        (file_id, md.source_type, md.genre_tag, md.genre_confidence,
         md.bucket_origin, str(file_path.resolve()),
         stat.st_size, datetime.fromtimestamp(stat.st_mtime),
         md.data_quality, json.dumps(md.issue_flags) if md.issue_flags else None),
    )


def _insert_row(conn, table: str, row: dict) -> None:
    cols = list(row.keys())
    placeholders = ", ".join("?" for _ in cols)
    col_list = ", ".join(cols)
    conn.execute(f"INSERT OR REPLACE INTO {table} ({col_list}) VALUES ({placeholders})",
                 tuple(row[c] for c in cols))


# ── Public entry point ───────────────────────────────────────────────────────

def extract_als(
    project_folder_path: Path,
    source_type: str,
    genre_tag: str | None,
    bucket_origin: str,
    *,
    conn,
) -> FileExtractionResult:
    """Run the full extraction pipeline for one project folder. `conn` is a
    duckdb connection — typically `extraction.extraction_db.connect()`."""
    folder = Path(project_folder_path)

    # 1. Pick canonical .als
    sel: VersionSelection = select_canonical_als(folder)
    if sel.selected_als is None:
        return FileExtractionResult(
            file_id="-",
            status="no_canonical_als",
            file_path=str(folder),
            source_type=source_type,
            genre_tag=genre_tag,
            bucket_origin=bucket_origin,
            error_message=sel.reasoning,
        )

    als_path = Path(sel.selected_path)
    file_id  = _file_id(als_path)

    # 2. Metadata extraction
    md = extract_metadata(str(als_path))
    # The caller's `genre_tag` parameter is a hint used when the path itself
    # doesn't reveal genre (owned/ or Tasadi Remixes). We override it later
    # with post-parse genre_detector output, but accept it as the initial value.
    if md.genre_tag in (None, "_pending"):
        md.genre_tag = genre_tag

    # 3. Parse the .als
    try:
        with open(als_path, "rb") as f:
            data = parse_als(f.read())
    except Exception as exc:
        logger.exception("parse_als failed for %s", als_path)
        return FileExtractionResult(
            file_id=file_id, status="error", file_path=str(als_path),
            source_type=md.source_type, genre_tag=md.genre_tag,
            bucket_origin=md.bucket_origin,
            error_message=f"parse_als: {type(exc).__name__}: {exc}",
        )

    # 3a. Post-parse genre detection — required for sources where the folder
    # tree doesn't encode genre (owned/) or where it deliberately defers
    # ("Tasadi Remixes" reference bucket and "Taste of Nitonia" Nitonia bucket
    # both set genre_tag="_pending" so we resolve them here). Same path runs
    # the same genre_detector the runtime analyzer uses; confidence < 0.5 →
    # "unknown" rather than guessing.
    needs_post_parse_genre = (
        md.source_type == "owned"
        or md.bucket_origin == "Tasadi Remixes"
        or md.genre_tag == "_pending"
    )
    if needs_post_parse_genre:
        try:
            from genre_detector import detect_genre
            gres = detect_genre(data)
            conf = gres.top[0].confidence if gres.top else 0.0
            md.genre_confidence = round(conf, 4)
            if conf < 0.5 or not gres.detected:
                md.genre_tag = "unknown"
            else:
                md.genre_tag = gres.detected.lower().replace(" ", "_")
        except Exception as exc:
            logger.warning("genre_detector failed for %s: %s", als_path.name, exc)
            md.genre_tag = "unknown"
            md.genre_confidence = 0.0

    # 4. Pattern extraction — gated by SOURCE_RULES
    rules = SOURCE_RULES.get(source_type, {})
    notes: list[str] = []

    def safe(name: str, fn):
        try:
            return fn()
        except Exception as exc:
            tb = traceback.format_exc().splitlines()[-1]
            notes.append(f"{name}: {tb}")
            logger.warning("Extractor %s failed on %s: %s", name, als_path.name, exc)
            return None

    harmonic_row     = safe("harmonic_motion",  lambda: _extract_harmonic_motion(data, file_id))   if rules.get("harmonic_motion")   == "full" else None
    rhythm_pair      = safe("rhythmic_profile", lambda: _extract_rhythmic_profile(data, file_id))  if rules.get("rhythmic_profile")  == "full" else (None, [])
    structural_row   = safe("structural_template", lambda: _extract_structural_template(data, file_id)) if rules.get("structural_template") == "full" else None
    contour_rows     = safe("melodic_contour",  lambda: _extract_melodic_contour(data, file_id, source_type)) if rules.get("melodic_contour") in ("full", "shape_only") else []
    production_row   = safe("production_pattern", lambda: _extract_production_pattern(data, file_id))   if rules.get("production_pattern") == "full" else None
    voice_rows       = safe("voice_leading",    lambda: _extract_voice_leading(data, file_id))     if rules.get("voice_leading")     == "full" else []
    transition_rows  = safe("transition_pattern", lambda: _extract_transition_pattern(data, file_id)) if rules.get("transition_pattern") == "full" else []

    # 5. Atomic write
    try:
        conn.execute("BEGIN")
        _insert_files_row(conn, file_id=file_id, md=md, file_path=als_path)

        if harmonic_row:    _insert_row(conn, "harmonic_motion",     harmonic_row)
        if structural_row:  _insert_row(conn, "structural_template", structural_row)
        if production_row:  _insert_row(conn, "production_pattern",  production_row)
        profile_row, element_rows = rhythm_pair if rhythm_pair is not None else (None, [])
        if profile_row:     _insert_row(conn, "rhythmic_profile",    profile_row)
        for r in (element_rows or []):  _insert_row(conn, "rhythmic_element", r)
        for r in (contour_rows or []):  _insert_row(conn, "melodic_contour",  r)
        for r in (voice_rows   or []):  _insert_row(conn, "voice_leading",    r)
        for r in (transition_rows or []): _insert_row(conn, "transition_pattern", r)

        # If any pattern fn failed, downgrade data_quality to 'partial'
        if notes:
            conn.execute(
                "UPDATE files SET data_quality='partial', issue_flags=? WHERE file_id=?",
                (json.dumps(notes), file_id),
            )

        # Provenance row
        conn.execute(
            """INSERT OR REPLACE INTO source_attribution
               (file_id, attribution_text, transcriber, original_artist)
               VALUES (?, ?, ?, ?)""",
            (file_id,
             f"{md.artist or ''} - {md.track_hint or ''}".strip(" -") or md.bucket_origin,
             md.transcriber, md.artist),
        )

        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise

    status = "partial" if notes else "ok"
    return FileExtractionResult(
        file_id=file_id, status=status, file_path=str(als_path),
        source_type=md.source_type, genre_tag=md.genre_tag,
        bucket_origin=md.bucket_origin, extraction_notes=notes,
    )
