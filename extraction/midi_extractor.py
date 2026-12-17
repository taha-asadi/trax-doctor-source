"""MIDI file pattern extractor — Phase 2A.0 Step 3b.

Reads raw .mid files via mido. Community MIDIs come in many formats (single-
element, multi-track labeled, multi-track unlabeled, single-track mixed,
loop fragments). Step 3b addendum requires a track-classification phase
BEFORE pattern extraction so per-file completeness can be characterized.

Classification priority (first hit wins):
  1. Filename keywords           (conf 0.9)
  2. MIDI track name keywords    (conf 0.85)
  3. MIDI channel 10 = drums     (conf 0.95)
  4. Musical content analysis    (conf 0.5–0.75)
  5. Default 'unknown'           (conf 0.0)

After classification, compute midi_type + midi_completeness summarizing what
the file contained. Then run extractors only on tracks that exist — never
fail because data is incomplete.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from struct import error as struct_error
from typing import Optional

import mido

from extraction.classifiers import drum_pattern as dp
from extraction.classifiers import contour_shape as cs
from extraction.classifiers import voice_leading as vl
from extraction.classifiers import roman_numeral as rn
from extraction.classifiers import phrase_detector as pd
from extraction.metadata_extractor import SOURCE_RULES, extract_metadata

logger = logging.getLogger(__name__)


# ── Result type ───────────────────────────────────────────────────────────────

@dataclass
class MidiExtractionResult:
    file_id:          str
    status:           str           # "ok" | "partial" | "error" | "empty"
    file_path:        Optional[str] = None
    source_type:      Optional[str] = None
    genre_tag:        Optional[str] = None
    midi_type:        Optional[str] = None
    midi_completeness: Optional[str] = None
    error_message:    Optional[str] = None
    extraction_notes: list[str]     = field(default_factory=list)
    # Summary of EVERY classified track in the file (not just drum/bass which
    # are the only ones that land in rhythmic_element). Carried on the result
    # so batch reports / harnesses can audit the classification cascade
    # end-to-end without a schema change.
    track_classifications: list[dict] = field(default_factory=list)


# ── Track classification ─────────────────────────────────────────────────────

@dataclass
class ClassifiedTrack:
    track_idx:    int
    track_name:   str
    role:         str       # see ROLE_VOCAB
    confidence:   float
    method:       str       # "filename" | "track_name" | "channel_10" | "musical_analysis" | "default_unknown"
    notes:        list      # list[mido.Message] note_on/note_off events for this track
    n_notes:      int       # count of note_on events
    pitch_range:  tuple[int, int] | None
    max_polyphony: int

ROLE_VOCAB = {
    "kick", "snare", "hat_closed", "hat_open", "perc",
    "bass", "sub_bass", "lead", "chord", "pad",
    "vocal", "fx", "unknown",
}

# Keyword sets for strategies 1 & 2
_KW_TO_ROLE: list[tuple[tuple[str, ...], str]] = [
    (("sub_bass", "subbass", "sub bass", "808"),    "sub_bass"),
    (("bass", "bassline", "bs_", "_bs"),             "bass"),
    (("mainlead", "main_lead", "lead", "melody", "riff", "hook", "arp"), "lead"),
    (("piano", "chord", "pad", "string", "strings", "pluck"), "chord"),
    (("kick", "bd ", "_bd", " bd", "bassdrum"),       "kick"),
    (("snare", "clap", "sd ", "_sd", " sd"),         "snare"),
    (("hat_closed", "closedhat", "ch ", "_ch"),       "hat_closed"),
    (("hat_open", "openhat", "oh ", "_oh"),           "hat_open"),
    (("hat", "hihat", "hh"),                         "hat_closed"),
    (("perc", "percussion", "cymbal", "ride"),       "perc"),
    (("vocal", "vox", "voice"),                      "vocal"),
    (("fx", "sweep", "riser", "impact"),             "fx"),
]


def _classify_by_keyword(text: str) -> Optional[str]:
    t = text.lower()
    for keywords, role in _KW_TO_ROLE:
        if any(kw in t for kw in keywords):
            return role
    return None


def _classify_by_musical_content(
    notes: list[mido.Message],
    *,
    ticks_per_beat: int,
) -> tuple[Optional[str], float]:
    """Strategy 4: classify by pitch range / polyphony / density / duration.
    Returns (role, confidence). Confidence varies by signal strength."""
    if not notes:
        return None, 0.0
    pitches = [m.note for m in notes if m.type == "note_on" and m.velocity > 0]
    if not pitches:
        return None, 0.0

    p_min, p_max = min(pitches), max(pitches)
    p_range = p_max - p_min

    # Polyphony — count active notes at each note_on time (within a tick window)
    active = 0
    max_poly = 0
    for m in notes:
        if m.type == "note_on" and m.velocity > 0:
            active += 1
            max_poly = max(max_poly, active)
        elif m.type in ("note_off",) or (m.type == "note_on" and m.velocity == 0):
            active = max(0, active - 1)

    distinct = len(set(pitches))

    # Drum-ish: monotonic single-pitch behavior in GM drum range
    if 35 <= p_min and p_max <= 81 and distinct <= 8 and max_poly <= 2:
        if distinct == 1:
            if p_min in (35, 36):
                return "kick", 0.7
            if p_min in (38, 40):
                return "snare", 0.7
            if p_min in (42, 44):
                return "hat_closed", 0.7
            if p_min == 46:
                return "hat_open", 0.7
        # Multi-pitch drum kit
        return "perc", 0.55

    # Bass: low pitch range, monophonic
    if p_max <= 60 and max_poly <= 2:
        if p_max <= 36:
            return "sub_bass", 0.7
        return "bass", 0.7

    # Chord/pad: polyphonic, low-density
    if max_poly >= 3:
        return "chord", 0.6

    # Lead: medium-high range, monophonic, melodic
    if p_min >= 48 and p_range <= 24 and max_poly <= 2:
        return "lead", 0.65

    return "unknown", 0.3


def _classify_track(
    track: mido.MidiTrack,
    track_idx: int,
    filename: str,
    ticks_per_beat: int,
) -> ClassifiedTrack:
    """Run the 5-strategy classification priority chain."""
    # Collect notes + check for channel 10 (zero-indexed as 9 in mido)
    notes = [m for m in track if m.type in ("note_on", "note_off")]
    n_on = sum(1 for m in notes if m.type == "note_on" and m.velocity > 0)
    pitches = [m.note for m in notes if m.type == "note_on" and m.velocity > 0]
    pitch_range = (min(pitches), max(pitches)) if pitches else None

    # Max polyphony
    active, max_poly = 0, 0
    for m in notes:
        if m.type == "note_on" and m.velocity > 0:
            active += 1
            max_poly = max(max_poly, active)
        else:
            active = max(0, active - 1)

    # Track name from a meta message if present
    track_name = ""
    for m in track:
        if m.type == "track_name":
            track_name = m.name or ""
            break

    # Strategy 3 — channel 10 = drums (GM convention; mido uses 0-based channels)
    channels = {m.channel for m in notes if hasattr(m, "channel")}
    if 9 in channels:
        # Refine to specific drum-element by dominant pitch
        if pitches:
            top_pitch = Counter(pitches).most_common(1)[0][0]
            if top_pitch in (35, 36):
                return ClassifiedTrack(track_idx, track_name, "kick", 0.95, "channel_10",
                                        notes, n_on, pitch_range, max_poly)
            if top_pitch in (38, 40):
                return ClassifiedTrack(track_idx, track_name, "snare", 0.95, "channel_10",
                                        notes, n_on, pitch_range, max_poly)
            if top_pitch in (42, 44):
                return ClassifiedTrack(track_idx, track_name, "hat_closed", 0.95, "channel_10",
                                        notes, n_on, pitch_range, max_poly)
            if top_pitch == 46:
                return ClassifiedTrack(track_idx, track_name, "hat_open", 0.95, "channel_10",
                                        notes, n_on, pitch_range, max_poly)
        return ClassifiedTrack(track_idx, track_name, "perc", 0.95, "channel_10",
                                notes, n_on, pitch_range, max_poly)

    # Strategy 2 — track name keywords
    if track_name:
        role = _classify_by_keyword(track_name)
        if role:
            return ClassifiedTrack(track_idx, track_name, role, 0.85, "track_name",
                                    notes, n_on, pitch_range, max_poly)

    # Strategy 1 — filename keywords (only meaningful for single-track files,
    # but we run it on all tracks since filename is the strongest signal when
    # track is otherwise unidentified)
    role = _classify_by_keyword(filename)
    if role:
        return ClassifiedTrack(track_idx, track_name, role, 0.9, "filename",
                                notes, n_on, pitch_range, max_poly)

    # Strategy 4 — musical content
    role, conf = _classify_by_musical_content(notes, ticks_per_beat=ticks_per_beat)
    if role and role != "unknown":
        return ClassifiedTrack(track_idx, track_name, role, conf, "musical_analysis",
                                notes, n_on, pitch_range, max_poly)

    # Strategy 5 — default unknown
    return ClassifiedTrack(track_idx, track_name, "unknown", 0.0, "default_unknown",
                            notes, n_on, pitch_range, max_poly)


# ── Completeness summary ─────────────────────────────────────────────────────

_DRUM_ROLES     = {"kick", "snare", "hat_closed", "hat_open", "perc"}
_HARMONIC_ROLES = {"chord", "pad"}
_MELODIC_ROLES  = {"lead"}
_BASS_ROLES     = {"bass", "sub_bass"}


def _summarize_completeness(classified: list[ClassifiedTrack]) -> tuple[str, str]:
    """Return (midi_type, midi_completeness)."""
    roles = {ct.role for ct in classified if ct.n_notes > 0}
    has_drums    = bool(roles & _DRUM_ROLES)
    has_bass     = bool(roles & _BASS_ROLES)
    has_harmonic = bool(roles & _HARMONIC_ROLES)
    has_melodic  = bool(roles & _MELODIC_ROLES)

    if has_drums and has_bass and has_harmonic and has_melodic:
        return "full_track", "full"
    if has_drums and has_bass and not (has_harmonic or has_melodic):
        return "rhythm_section_only", "partial"
    if has_harmonic and not has_drums and not has_melodic:
        return "harmonic_only", "partial"
    if has_melodic and not has_drums and not has_harmonic and not has_bass:
        return "lead_only", "partial"
    if has_bass and not has_drums and not has_harmonic and not has_melodic:
        return "bass_only", "partial"
    if has_drums and not has_bass and not has_harmonic and not has_melodic:
        return "drum_only", "partial"
    return "mixed_partial", "partial"


# ── Note-event reconstruction ────────────────────────────────────────────────

@dataclass
class MidiNote:
    pitch:    int
    start_beats: float
    duration_beats: float
    velocity: int


def _reconstruct_notes(track: mido.MidiTrack, ticks_per_beat: int) -> list[MidiNote]:
    """Convert a track's note_on/note_off stream into MidiNote records with
    beat-relative timings. Discards events outside note_on/note_off."""
    events: list[MidiNote] = []
    abs_ticks = 0
    open_notes: dict[int, tuple[int, int]] = {}    # pitch -> (start_tick, velocity)
    for m in track:
        abs_ticks += m.time
        if m.type == "note_on" and m.velocity > 0:
            open_notes[m.note] = (abs_ticks, m.velocity)
        elif m.type in ("note_off",) or (m.type == "note_on" and m.velocity == 0):
            if m.note in open_notes:
                start_tick, vel = open_notes.pop(m.note)
                events.append(MidiNote(
                    pitch=m.note,
                    start_beats=start_tick / ticks_per_beat,
                    duration_beats=(abs_ticks - start_tick) / ticks_per_beat,
                    velocity=vel,
                ))
    events.sort(key=lambda n: n.start_beats)
    return events


# ── Pattern extractors ────────────────────────────────────────────────────────

def _midi_total_bars(notes: list[MidiNote], beats_per_bar: int) -> float:
    if not notes:
        return 0.0
    last = max(n.start_beats + n.duration_beats for n in notes)
    return last / max(beats_per_bar, 1)


def _midi_harmonic_motion(file_id: str, classified: list[ClassifiedTrack],
                          ticks_per_beat: int, bpb: int) -> Optional[dict]:
    """Extract harmonic motion from chord/pad tracks if present."""
    harmonic_tracks = [ct for ct in classified if ct.role in _HARMONIC_ROLES and ct.n_notes > 0]
    if not harmonic_tracks:
        return None

    # Combine all harmonic notes, detect chords by chunking into half-bar
    # windows and matching pitch-class sets
    all_notes: list[MidiNote] = []
    for ct in harmonic_tracks:
        all_notes.extend(_reconstruct_notes(_track_from_classified(ct), ticks_per_beat))
    if not all_notes:
        return None

    # Pitch-class pool for key detection
    pcs = Counter(n.pitch % 12 for n in all_notes)
    if not pcs:
        return None
    # Use highest occupancy + perfect-fifth check for key guess (very simple)
    root_pc, scale = _guess_key(pcs)

    # Walk window-by-window for chord detection
    chunk_beats = 2.0  # half-bar in 4/4
    if not all_notes:
        return None
    max_t = max(n.start_beats + n.duration_beats for n in all_notes)
    chord_seq: list[str] = []
    chord_counts = Counter()

    from als_parser import _match_chord
    cur = 0.0
    while cur < max_t:
        win_pcs = {n.pitch % 12 for n in all_notes
                   if n.start_beats < cur + chunk_beats and n.start_beats + n.duration_beats > cur}
        if win_pcs:
            root, suffix = _match_chord(win_pcs)
            chord = f"{root}{suffix}"
            if not chord_seq or chord_seq[-1] != chord:
                chord_seq.append(chord)
            chord_counts[chord] += 1
        cur += chunk_beats

    if not chord_seq:
        return None

    roman_seq = [rn.chord_to_roman(c, root_pc, scale) for c in chord_seq]
    roman_seq = [r for r in roman_seq if r]

    total = sum(chord_counts.values()) or 1
    max_dominance = max(chord_counts.values()) / total

    return {
        "file_id":                  file_id,
        "detected_key":             f"{_PITCH_NAMES[root_pc]} {scale}",
        "key_signature_normalized": scale.lower(),
        "key_confidence":           None,
        "unique_chord_count":       len(chord_counts),
        "max_chord_dominance":      round(max_dominance, 4),
        "has_dominant_resolution":  rn.detect_dominant_resolution(roman_seq),
        "modal_color":              rn.modal_color(root_pc, scale, set(pcs.keys())),
        "progressions_json":        json.dumps({
            "chord_sequence":  chord_seq[:64],
            "roman_sequence":  roman_seq[:64],
        }),
    }


_PITCH_NAMES = ["C","C#","D","D#","E","F","F#","G","G#","A","A#","B"]


def _guess_key(pc_counts: Counter) -> tuple[int, str]:
    """Very rough key guess from pitch-class counts. Returns (root_pc, 'Major'|'Minor')."""
    if not pc_counts:
        return 0, "Major"
    # Most-played pitch class — biased toward minor since trance/EDM is overwhelmingly minor
    top_pc = pc_counts.most_common(1)[0][0]
    # If raised 3rd is more present than flat 3rd, call it major
    maj3 = (top_pc + 4) % 12
    min3 = (top_pc + 3) % 12
    return top_pc, "Major" if pc_counts.get(maj3, 0) > pc_counts.get(min3, 0) else "Minor"


def _track_from_classified(ct: ClassifiedTrack) -> mido.MidiTrack:
    """Shim so we can keep ct.notes around without re-wrapping. mido tracks
    are iterables of messages, and ct.notes already IS that subset."""
    t = mido.MidiTrack()
    t.extend(ct.notes)
    return t


def _midi_rhythmic_profile(file_id: str, classified: list[ClassifiedTrack],
                            ticks_per_beat: int, bpb: int, bpm: float) -> tuple[dict, list[dict]]:
    profile = {"file_id": file_id, "bpm": bpm}

    element_rows: list[dict] = []
    total_bars: float = 0.0

    for ct in classified:
        if ct.role not in _DRUM_ROLES | _BASS_ROLES or ct.n_notes == 0:
            continue
        notes = _reconstruct_notes(_track_from_classified(ct), ticks_per_beat)
        if not notes:
            continue
        total_bars = max(total_bars, _midi_total_bars(notes, bpb))

        times = [n.start_beats for n in notes]
        if ct.role in _DRUM_ROLES:
            bins = dp.quantize_to_bar_grid(times, bpb)
            pattern_hash = dp.classify_drum_pattern(bins)
        else:
            pattern_hash = None
        element_rows.append({
            "file_id":                              file_id,
            "element_type":                         ct.role,
            "notes_per_bar":                        round(len(times) / max(total_bars, 0.01), 2),
            "pattern_hash":                         pattern_hash,
            "syncopation":                          _sync_score(times),
            "track_classification_confidence":      round(ct.confidence, 2),
            "track_classification_method":          ct.method,
        })

    # Deduplicate (file_id, element_type) — primary key. Combine duplicates
    # by summing notes and averaging sync. Keep best confidence.
    by_elem: dict[str, dict] = {}
    for r in element_rows:
        e = r["element_type"]
        if e in by_elem:
            existing = by_elem[e]
            existing["notes_per_bar"] = round(
                (existing["notes_per_bar"] + r["notes_per_bar"]) / 2, 2)
            existing["syncopation"] = round(
                (existing["syncopation"] + r["syncopation"]) / 2, 4)
            if r["track_classification_confidence"] and (
                existing["track_classification_confidence"] is None
                or r["track_classification_confidence"] > existing["track_classification_confidence"]
            ):
                existing["track_classification_confidence"] = r["track_classification_confidence"]
                existing["track_classification_method"]     = r["track_classification_method"]
        else:
            by_elem[e] = r

    return profile, list(by_elem.values())


def _sync_score(times: list[float]) -> float:
    if not times:
        return 0.0
    on_beat = sum(1 for t in times if (t % 1.0) < 0.06 or (t % 1.0) > 0.94)
    return round(1.0 - on_beat / len(times), 4)


def _midi_structural_template(file_id: str, classified: list[ClassifiedTrack],
                                ticks_per_beat: int, bpb: int, bpm: float) -> Optional[dict]:
    """Compute total_bars and a single-section template — community MIDIs are
    typically loops or fragments, so we don't try to detect intro/build/drop."""
    all_notes: list[MidiNote] = []
    for ct in classified:
        all_notes.extend(_reconstruct_notes(_track_from_classified(ct), ticks_per_beat))
    if not all_notes:
        return None

    total_bars = round(_midi_total_bars(all_notes, bpb), 2)
    duration_sec = (total_bars * bpb) / max(bpm, 1.0) * 60.0

    if total_bars <= 16:
        section_label = "loop"
        notes_json = json.dumps({"reason": "loop_only", "bars": total_bars})
    elif total_bars <= 32:
        section_label = "fragment"
        notes_json = json.dumps({"reason": "fragment_only", "bars": total_bars})
    else:
        section_label = "main"
        notes_json = None

    sections = [{
        "label":       section_label,
        "start_bar":   0.0,
        "end_bar":     total_bars,
        "length_bars": total_bars,
    }]

    return {
        "file_id":              file_id,
        "total_bars":           total_bars,
        "total_duration_sec":   round(duration_sec, 1),
        "peak_position_pct":    50,
        "valley_position_pct":  0,
        "valley_depth":         0.0,
        "sections_json":        json.dumps(sections),
    }, notes_json


# ── MIDI melodic_contour (Path C — community_midi phrase extraction) ──────
# Walks all classified tracks that carry melodic content (lead / chord / pad —
# i.e. anything not in the drum/bass/fx/vocal pure-percussion buckets) and
# emits one row per detected phrase. Phrase boundary detection reuses the
# same gap-based segmentation used by als_extractor.
#
# `allowlist` is the SOURCE_RULES value for this source's melodic_contour.
# When "full", interval_pattern + rhythmic_pattern_hash are populated — those
# are the fields PhraseLibrary needs to reconstruct phrases into MIDI.

_MELODIC_ROLES_FOR_PHRASES = {"lead", "chord", "pad"}


def _midi_melodic_contour(file_id: str, classified: list[ClassifiedTrack],
                           ticks_per_beat: int, bpb: int,
                           allowlist: Optional[str] = None) -> list[dict]:
    """Phrase rows for all melodically-relevant tracks in a community MIDI."""
    rows: list[dict] = []
    phrase_idx_global = 0

    for ct in classified:
        if ct.role not in _MELODIC_ROLES_FOR_PHRASES or ct.n_notes == 0:
            continue
        notes = _reconstruct_notes(_track_from_classified(ct), ticks_per_beat)
        if len(notes) < 3:
            continue   # too short to call a phrase

        # phrase_detector wants NoteEvent-shaped objects with start_beats +
        # duration_beats. MidiNote already has those names.
        phrases = pd.detect_phrases(
            notes,
            beats_per_bar=bpb,
            gap_threshold_bars=1.0,
            section_boundaries=None,
        )
        for ph in phrases:
            if len(ph.notes) < 3:
                continue
            intervals = cs.intervals_from_notes(ph.notes)
            shape = cs.classify_contour(intervals)
            length_bars = round((ph.end_beats - ph.start_beats) / bpb, 2)
            row = {
                "file_id":               file_id,
                "phrase_idx":            phrase_idx_global,
                "section":               ph.section,
                "phrase_length_bars":    length_bars,
                "contour_shape":         shape,
                "interval_pattern":      None,
                "rhythmic_pattern_hash": None,
            }
            if allowlist == "full":
                row["interval_pattern"]      = cs.interval_pattern_str(intervals)
                row["rhythmic_pattern_hash"] = cs.rhythmic_pattern_hash(ph.notes)
            rows.append(row)
            phrase_idx_global += 1
    return rows


def _midi_voice_leading(file_id: str, classified: list[ClassifiedTrack],
                        ticks_per_beat: int, bpb: int) -> list[dict]:
    """Build voice-leading rows from the chord sequence in the harmonic_motion
    output. We rebuild the chord sequence here (no global cache) for simplicity."""
    harmonic_tracks = [ct for ct in classified if ct.role in _HARMONIC_ROLES and ct.n_notes > 0]
    if not harmonic_tracks:
        return []
    all_notes: list[MidiNote] = []
    for ct in harmonic_tracks:
        all_notes.extend(_reconstruct_notes(_track_from_classified(ct), ticks_per_beat))
    if not all_notes:
        return []

    from als_parser import _match_chord
    chunk = 2.0
    max_t = max(n.start_beats + n.duration_beats for n in all_notes)
    seq: list[str] = []
    cur = 0.0
    while cur < max_t:
        win = {n.pitch % 12 for n in all_notes
               if n.start_beats < cur + chunk and n.start_beats + n.duration_beats > cur}
        if win:
            root, suffix = _match_chord(win)
            ch = f"{root}{suffix}"
            if not seq or seq[-1] != ch:
                seq.append(ch)
        cur += chunk
    if len(seq) < 2:
        return []

    pair_counts: Counter = Counter()
    for a, b in zip(seq, seq[1:]):
        pair_counts[(a, b)] += 1

    return [{
        "file_id":         file_id,
        "from_chord":      a,
        "to_chord":        b,
        "motion_pattern":  vl.classify_voice_leading(a, b),
        "frequency":       freq,
    } for (a, b), freq in pair_counts.items()]


# ── DB write helpers ─────────────────────────────────────────────────────────

def _insert_row(conn, table: str, row: dict) -> None:
    cols = list(row.keys())
    placeholders = ", ".join("?" for _ in cols)
    col_list = ", ".join(cols)
    conn.execute(f"INSERT OR REPLACE INTO {table} ({col_list}) VALUES ({placeholders})",
                 tuple(row[c] for c in cols))


def _file_id(path: str | Path) -> str:
    return hashlib.sha1(str(Path(path).resolve()).encode("utf-8")).hexdigest()[:16]


# ── Public entry point ───────────────────────────────────────────────────────

def extract_midi(
    midi_file_path: Path,
    source_type: str,
    genre_tag: str,
    bucket_origin: str,
    *,
    conn,
) -> MidiExtractionResult:
    """Read a .mid, classify its tracks, extract patterns, write to DuckDB."""
    midi_path = Path(midi_file_path)
    file_id   = _file_id(midi_path)

    # Metadata extraction handles filename → transcriber/genre etc.
    # Falls back to a minimal stub when the path doesn't sit under any
    # known source root (tmp paths during testing, ad-hoc invocations).
    try:
        md = extract_metadata(str(midi_path))
    except ValueError:
        from extraction.metadata_extractor import FileMetadata
        md = FileMetadata(
            file_path=str(midi_path),
            source_type=source_type,
            bucket_origin=bucket_origin,
            genre_tag=genre_tag,
        )

    try:
        mid = mido.MidiFile(str(midi_path))
    except (OSError, EOFError, ValueError, IndexError, KeyError, struct_error) as exc:
        # Corrupt/malformed MIDIs are common in the community archive — surface
        # the failure compactly so batch logs at 5k+ scale stay readable. Only
        # the exception type + message are captured; no traceback emitted.
        logger.warning("mido failed on %s: %s: %s", midi_path.name, type(exc).__name__, exc)
        return MidiExtractionResult(
            file_id=file_id, status="error", file_path=str(midi_path),
            source_type=source_type, genre_tag=genre_tag,
            error_message=f"mido: {type(exc).__name__}: {exc}",
        )
    except Exception as exc:
        # Truly unexpected exception type — still log compactly (no traceback)
        logger.warning("mido unexpected failure on %s: %s: %s", midi_path.name, type(exc).__name__, exc)
        return MidiExtractionResult(
            file_id=file_id, status="error", file_path=str(midi_path),
            source_type=source_type, genre_tag=genre_tag,
            error_message=f"mido: {type(exc).__name__}: {exc}",
        )

    ticks_per_beat = mid.ticks_per_beat or 480

    # Estimate BPM from first tempo meta-event; default 128
    bpm = 128.0
    for track in mid.tracks:
        for msg in track:
            if msg.type == "set_tempo":
                bpm = round(mido.tempo2bpm(msg.tempo), 2)
                break
        else:
            continue
        break

    # Time signature — default 4/4
    bpb = 4
    for track in mid.tracks:
        for msg in track:
            if msg.type == "time_signature":
                bpb = msg.numerator
                break
        else:
            continue
        break

    # Classify every track
    classified: list[ClassifiedTrack] = []
    for i, track in enumerate(mid.tracks):
        ct = _classify_track(track, i, midi_path.name, ticks_per_beat)
        if ct.n_notes > 0:
            classified.append(ct)

    if not classified:
        # No notes anywhere — completely empty MIDI
        return MidiExtractionResult(
            file_id=file_id, status="empty", file_path=str(midi_path),
            source_type=source_type, genre_tag=genre_tag,
            error_message="no note events in file",
        )

    midi_type, midi_completeness = _summarize_completeness(classified)
    rules = SOURCE_RULES.get(source_type, {})
    notes_list: list[str] = []

    def safe(name: str, fn):
        try:
            return fn()
        except Exception as exc:
            notes_list.append(f"{name}: {type(exc).__name__}: {exc}")
            logger.warning("MIDI extractor %s failed on %s: %s", name, midi_path.name, exc)
            return None

    harmonic_row = safe("harmonic_motion", lambda: _midi_harmonic_motion(file_id, classified, ticks_per_beat, bpb)) if rules.get("harmonic_motion") == "full" else None
    rhythm_pair  = safe("rhythmic_profile", lambda: _midi_rhythmic_profile(file_id, classified, ticks_per_beat, bpb, bpm)) if rules.get("rhythmic_profile") == "full" else (None, [])
    struct_res   = safe("structural_template", lambda: _midi_structural_template(file_id, classified, ticks_per_beat, bpb, bpm)) if rules.get("structural_template") == "full" else None
    voice_rows   = safe("voice_leading", lambda: _midi_voice_leading(file_id, classified, ticks_per_beat, bpb)) if rules.get("voice_leading") == "full" else []
    contour_rows = safe("melodic_contour", lambda: _midi_melodic_contour(file_id, classified, ticks_per_beat, bpb, rules.get("melodic_contour"))) if rules.get("melodic_contour") in ("full", "shape_only") else []
    structural_row = struct_res[0] if struct_res else None
    structural_notes_json = struct_res[1] if struct_res else None

    stat = midi_path.stat()
    data_quality = "partial" if midi_completeness == "partial" or notes_list else md.data_quality

    try:
        conn.execute("BEGIN")
        conn.execute(
            """INSERT OR REPLACE INTO files
               (file_id, source_type, genre_tag, bucket_origin, file_path, file_size,
                file_modified, data_quality, issue_flags, midi_type, midi_completeness)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (file_id, source_type, genre_tag, bucket_origin, str(midi_path.resolve()),
             stat.st_size, datetime.fromtimestamp(stat.st_mtime),
             data_quality, json.dumps(notes_list) if notes_list else None,
             midi_type, midi_completeness),
        )

        if harmonic_row:   _insert_row(conn, "harmonic_motion",     harmonic_row)
        if structural_row:
            if structural_notes_json:
                structural_row = {**structural_row}
            _insert_row(conn, "structural_template", structural_row)
        profile_row, element_rows = rhythm_pair if rhythm_pair is not None else (None, [])
        if profile_row:    _insert_row(conn, "rhythmic_profile",    profile_row)
        for r in (element_rows or []): _insert_row(conn, "rhythmic_element", r)
        for r in (voice_rows   or []): _insert_row(conn, "voice_leading",    r)
        for r in (contour_rows or []): _insert_row(conn, "melodic_contour",  r)

        conn.execute(
            """INSERT OR REPLACE INTO source_attribution
               (file_id, attribution_text, transcriber, original_artist)
               VALUES (?, ?, ?, ?)""",
            (file_id,
             midi_path.stem,
             md.transcriber, md.artist),
        )

        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise

    status = "partial" if notes_list or midi_completeness == "partial" else "ok"
    classifications_summary = [
        {
            "track_idx":  ct.track_idx,
            "track_name": ct.track_name,
            "role":       ct.role,
            "method":     ct.method,
            "confidence": round(ct.confidence, 2),
            "n_notes":    ct.n_notes,
        }
        for ct in classified
    ]
    return MidiExtractionResult(
        file_id=file_id, status=status, file_path=str(midi_path),
        source_type=source_type, genre_tag=genre_tag,
        midi_type=midi_type, midi_completeness=midi_completeness,
        extraction_notes=notes_list,
        track_classifications=classifications_summary,
    )
