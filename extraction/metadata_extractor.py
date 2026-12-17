"""Folder + filename metadata parsing for the Phase 2A.0 extraction pipeline.

Runs BEFORE any extractor reads file content. Maps an absolute path on disk
to a `FileMetadata` record containing source_type, bucket_origin, genre_tag,
and (for reference_remake) detected_key / bpm / artist / quality flags.

The SOURCE_RULES dict below is the single point of truth for the source-aware
field allowlist (legal architecture). Each extractor reads this dict before
processing each pattern type. None = skip the code path entirely.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

# ── Source-aware field allowlist (legal architecture, defense in depth) ──────
# Each extractor consults this dict BEFORE deciding whether to extract a
# pattern type for a given file. "None" = skip the code path entirely
# (the data simply never enters our pipeline). "shape_only" = call the
# extractor but zero out source-restricted fields before insert.

SOURCE_RULES: dict[str, dict[str, str | None]] = {
    "owned": {
        "harmonic_motion":     "full",
        "rhythmic_profile":    "full",
        "structural_template": "full",
        "melodic_contour":     "full",         # incl. interval_pattern + rhythmic_pattern_hash
        "production_pattern":  "full",
        "voice_leading":       "full",
        "transition_pattern":  "full",
    },
    "reference_remake": {
        "harmonic_motion":     "full",
        "rhythmic_profile":    "full",
        "structural_template": "full",
        "melodic_contour":     "shape_only",   # drops interval_pattern + rhythmic_pattern_hash
        "production_pattern":  "full",
        "voice_leading":       "full",
        "transition_pattern":  "full",         # transitions are structural, safe under Position B
    },
    "community_midi": {
        # Path C reversal (ADR-016, 2026-05-19): melodic_contour is now
        # extracted for community MIDIs as transformable phrase templates.
        # Light-strategy transformation is FORBIDDEN for these phrases by
        # PhraseTransformer (enforced in generators/phrase_transformer.py);
        # only medium/heavy strategies (which mutate intervals or extract
        # motifs) may use them. Phrase mixing further dilutes recognizability.
        "harmonic_motion":     "full",
        "rhythmic_profile":    "full",
        "structural_template": "full",
        "melodic_contour":     "full",         # WAS None — Path C (2026-05-19)
        "production_pattern":  None,           # MIDI lacks plugin chains
        "voice_leading":       "full",
        "transition_pattern":  "full",
    },
    "nitonia_template": {
        # Nitonia is Taha's own sample/template library — full extraction
        # is legally cleared (he owns these). Treated the same as owned/.
        "harmonic_motion":     "full",
        "rhythmic_profile":    "full",
        "structural_template": "full",
        "melodic_contour":     "full",
        "production_pattern":  "full",
        "voice_leading":       "full",
        "transition_pattern":  "full",
    },
}


# ── Folder-name → genre-tag normalization ────────────────────────────────────
# Display folder names → normalized snake_case tags. The Tasadi Remixes
# bucket uses "_pending" as a placeholder; per-file genre detection runs
# during extraction and overwrites genre_tag with the actual detection.

GENRE_FOLDER_TO_TAG: dict[str, str] = {
    "Driving Techno":           "driving_techno",
    "EDM General":              "edm_general",
    "Eurodance":                "eurodance",
    "Future Rave Mainstage":    "future_rave_mainstage",
    "Melodic Techno":           "melodic_techno",
    "Peak Time Techno":         "peak_time_techno",
    "Reggaeton":                "reggaeton",
    "Synthwave & Cryo HipHop":  "synthwave",
    "Tech House":               "tech_house",
    "Trance":                   "trance",
    "Tasadi Remixes":           "_pending",
}


# ── Folder-name regex for reference_remake projects ──────────────────────────
# Handles every variant observed in the real catalog:
#   "Dmin 150 - Let_Me_Hear_You [Rave]"
#   "Cmin Nemke - Stampedo (Ableton Remake)"                  ← no BPM, no dash before artist
#   "Amaj 134.99 Tiësto - Just Be (Ableton Remake)"           ← decimal BPM, no dash separator
#   "Gb min 128 Armin van Buuren feat. Anne Gudrun - Love …"  ← key has interior space
#   "Fmin 128 (variable bpm) - Hardwell - Mind Control"       ← BPM annotation
#   "Cmaj 126 KICKSTART1 ISSUE - David Guetta & MORTEN …"     ← flag in mid position
#   "Em 128 Elysian - Light Years (Ableton Remake)"           ← short mode "m"
#   "G#min 127  Dance Ableton Template - Baile-- Grooving …"  ← double space, embedded dashes
#
# When the regex doesn't match, the metadata extractor logs the folder name
# and tags the file data_quality='metadata_partial' — the file's pattern
# data still gets extracted, just without folder-derived fields.

_FOLDER_RE = re.compile(
    r"^(?P<key>[A-G][#b]?)\s*"                              # key letter + optional accidental
    r"(?P<mode>min|maj|m)?\s*"                              # optional mode suffix
    r"(?P<bpm>\d{2,3}(?:\.\d+)?)?\s*"                       # optional BPM, allows decimal
    r"(?:\((?P<bpm_note>[^)]+)\)\s*)?"                      # optional "(variable bpm)" annotation
    r"(?P<flags>(?:KICKSTART1|MISSING\s+PLUGINS|[^-]*?ISSUE)[^-]*)?\s*"
    r"-?\s*"                                                # optional separator dash
    r"(?P<artist_and_track>.+?)"                            # everything up to optional " -- " notes
    r"(?:\s+--\s+(?P<notes>.*))?$",
    re.IGNORECASE,
)


# ── Source-type classification from absolute path ────────────────────────────

_OWNED_MARKER             = "/trax-knowledge-source/owned/als-projects/"
_REFERENCE_REMAKE_MARKER  = "/trax-knowledge-source/reference/third-party-remakes/"
_COMMUNITY_MIDI_MARKER    = "/trax-knowledge-source/reference/midi-archive/"
_NITONIA_MARKER           = "/trax-knowledge-source/nitonia-library/"


# Nitonia genre-bracket suffix → snake_case tag. The bracket suffix in the
# filename ("[Big Room EDM Template]") is the most reliable signal — it appears
# inside every Nitonia .als filename regardless of which Production Suite the
# template was packaged under.
NITONIA_BRACKET_TO_TAG: dict[str, str] = {
    "Big Room EDM Template":   "big_room_edm",
    "Synthwave Template":      "synthwave",
    "Future Rave Template":    "future_rave_mainstage",
    "LoFi Template":           "lo-fi_hip_hop",
    "Disco House Template":    "disco_house",
    "Dance Pop Template":      "dance_pop",
    "Tech House Template":     "tech_house",
    "Techno Template":         "techno",
}

# Fallback by Production Suite folder name. Used when the bracket lookup
# can't resolve and the file isn't in the "Taste of Nitonia (Free)" bucket
# (which needs post-parse detection).
NITONIA_SUITE_TO_TAG: dict[str, str] = {
    "NITONIA - Addictive (Tech House & Progressive) [Production Suite]": "tech_house",
    "NITONIA - LoFi Latte (LoFi) [Production Suite]":                    "lo-fi_hip_hop",
    "NITONIA - Retroactive (Synthwave) [Production Suite]":              "synthwave",
    "NITONIA - Stadion (Big Room EDM) [Production Suite]":               "big_room_edm",
    "NITONIA - Underworld (Techno) [Production Suite]":                  "techno",
}

# Filename pattern:  "NITONIA - {NAME} {KEY}{MODE}? {BPM}bpm [{Genre} Template]{anything}.als"
# The key/BPM aren't strictly required for classification (we'd accept what
# we can parse) but the bracket suffix carries the genre signal.
_NITONIA_FILENAME_RE = re.compile(
    r"^NITONIA\s*-\s*(?P<name>.+?)\s+"
    r"(?P<key>[A-G][#b]?)\s*"
    r"(?P<mode>min|maj|m)?\s*"
    r"(?P<bpm>\d{2,3}(?:\.\d+)?)?\s*bpm\s*"
    r"\[(?P<genre_bracket>[^\]]+)\]"
    r"(?P<extra>.*)\.als$",
    re.IGNORECASE,
)


# ── Data class returned to extractors ────────────────────────────────────────

@dataclass
class FileMetadata:
    file_path:        str
    source_type:      str                # 'owned' | 'reference_remake' | 'community_midi'
    bucket_origin:    str | None         # original folder bucket — preserves curation signal
    genre_tag:        str | None         # normalized snake_case tag, or "_pending"
    detected_key:     str | None = None  # parsed from folder name (reference_remake only)
    bpm_hint:         float | None = None  # ditto — als/midi extraction will validate
    bpm_note:         str | None = None  # e.g. "variable bpm"
    artist:           str | None = None  # for reference_remake — stored in source_attribution
    track_hint:       str | None = None  # parsed from artist_and_track if a clean split exists
    notes:            str | None = None  # trailing "-- ..." comment
    transcriber:      str | None = None  # community_midi only — from filename if recognizable
    data_quality:     str = "full"       # 'full' | 'partial' | 'metadata_partial'
    issue_flags:      list = field(default_factory=list)   # str tokens OR {"key":"value"} dicts; JSON-serialized as files.issue_flags
    parse_warnings:   list[str] = field(default_factory=list)
    genre_confidence: float | None = None  # filled in by post-parse genre_detector when applicable (owned + Tasadi Remixes)


# ── Public entry point ───────────────────────────────────────────────────────

def extract_metadata(abs_path: str | Path) -> FileMetadata:
    """Parse an absolute filesystem path into a FileMetadata record.

    Never raises on malformed folder names. When the folder-name regex
    doesn't match, returns a record with data_quality='metadata_partial'
    and a parse_warning explaining what couldn't be parsed.
    """
    path = str(abs_path)
    source_type = _classify_source_type(path)
    if source_type == "owned":
        return _extract_owned(path)
    if source_type == "reference_remake":
        return _extract_reference_remake(path)
    if source_type == "community_midi":
        return _extract_community_midi(path)
    if source_type == "nitonia_template":
        return _extract_nitonia_template(path)
    raise ValueError(f"path is not under any recognized knowledge-source root: {path}")


def _classify_source_type(path: str) -> str:
    if _OWNED_MARKER in path:
        return "owned"
    if _REFERENCE_REMAKE_MARKER in path:
        return "reference_remake"
    if _COMMUNITY_MIDI_MARKER in path:
        return "community_midi"
    if _NITONIA_MARKER in path:
        return "nitonia_template"
    raise ValueError(f"unrecognized source root for path: {path}")


# ── Per-source extractors ────────────────────────────────────────────────────

def _extract_owned(path: str) -> FileMetadata:
    """Owned-material metadata. Genre tag stays None at this stage — the
    als_extractor will run genre_detector on the parsed ProjectData and
    update genre_tag with the actual detection."""
    return FileMetadata(
        file_path=path,
        source_type="owned",
        bucket_origin="owned/als-projects",
        genre_tag=None,
        data_quality="full",
    )


def _extract_reference_remake(path: str) -> FileMetadata:
    """Reference-remake metadata. Parses the per-project folder name for
    key/BPM/artist/quality. Genre tag comes from the parent folder. Special-
    cases the 'Tasadi Remixes' subfolder, where genre is resolved per-file
    after parsing (placeholder='_pending')."""
    # Path looks like:
    #   .../third-party-remakes/<Genre Folder>/<Project Folder>/<file>.als
    rel = path.split(_REFERENCE_REMAKE_MARKER, 1)[1]
    parts = [p for p in rel.split("/") if p]
    # Strip whitespace — some bucket folders on disk have trailing spaces
    # ("Synthwave & Cryo HipHop ") that would otherwise break the dict lookup
    # and silently drop the bucket's projects from aggregation.
    bucket_origin = parts[0].strip() if parts else None
    project_folder = parts[1] if len(parts) > 1 else None

    genre_tag = GENRE_FOLDER_TO_TAG.get(bucket_origin) if bucket_origin else None
    md = FileMetadata(
        file_path=path,
        source_type="reference_remake",
        bucket_origin=bucket_origin,
        genre_tag=genre_tag,
    )

    if not project_folder:
        md.data_quality = "metadata_partial"
        md.parse_warnings.append("no project folder in path")
        return md

    m = _FOLDER_RE.match(project_folder.strip())
    if not m:
        # Bucket exemption: Tasadi Remixes are Taha's own productions in
        # third-party-remakes/. They never follow the Key/BPM-prefixed
        # naming convention used by the genre buckets — they use the
        # original release title verbatim. Treat this as a known-good
        # alternate format, not a quality regression. Genre + key/BPM
        # come from als_extractor's per-file detection instead.
        if bucket_origin == "Tasadi Remixes":
            md.data_quality = "full"
            md.issue_flags.append({"folder_name_format": "non_standard_tasadi_remix"})
            md.artist = project_folder
            return md
        md.data_quality = "metadata_partial"
        md.parse_warnings.append(f"regex did not match folder: {project_folder!r}")
        # Still useful: store the folder name verbatim as artist hint.
        md.artist = project_folder
        return md

    # Normalize key + mode into a single readable string. "Cmin" → "C minor",
    # "Em" → "E minor" (mode='m' treated as minor), "Amaj" → "A major", etc.
    key_letter = m.group("key").strip()
    mode_raw   = (m.group("mode") or "").lower()
    mode_norm  = {"min": "minor", "m": "minor", "maj": "major"}.get(mode_raw)
    if mode_norm:
        md.detected_key = f"{key_letter} {mode_norm}"
    else:
        md.detected_key = key_letter

    bpm_str = m.group("bpm")
    if bpm_str:
        try:
            md.bpm_hint = float(bpm_str)
        except ValueError:
            md.parse_warnings.append(f"non-numeric BPM: {bpm_str!r}")

    md.bpm_note = m.group("bpm_note")

    flags_raw = m.group("flags")
    if flags_raw:
        flags = flags_raw.strip().upper()
        # Common flag tokens we surface to data_quality
        if "KICKSTART1" in flags:
            md.issue_flags.append("KICKSTART1")
        if "MISSING PLUGIN" in flags or "MISSING PLUGINS" in flags:
            md.issue_flags.append("MISSING_PLUGINS")
        if "ISSUE" in flags and not md.issue_flags:
            md.issue_flags.append("UNSPECIFIED_ISSUE")
        if md.issue_flags:
            md.data_quality = "partial"

    artist_and_track = (m.group("artist_and_track") or "").strip()
    # Light-touch split — "<artist> - <track>" if exactly one " - " present
    # and neither side is empty. Otherwise store everything as artist hint.
    if artist_and_track:
        split_points = [i for i, c in enumerate(artist_and_track)
                        if c == "-" and 0 < i < len(artist_and_track) - 1
                        and artist_and_track[i-1] == " "
                        and artist_and_track[i+1] == " "]
        if len(split_points) == 1:
            i = split_points[0]
            md.artist     = artist_and_track[:i].rstrip(" -")
            md.track_hint = artist_and_track[i+1:].lstrip(" -")
        else:
            md.artist = artist_and_track

    md.notes = m.group("notes")
    return md


def _extract_community_midi(path: str) -> FileMetadata:
    """Community-MIDI metadata. The archive is single-genre (trance-edm),
    so genre_tag is always 'trance'. Transcriber attribution parsed from
    filename if a recognizable convention is present."""
    bucket_origin = "trance-edm"
    p = Path(path)
    transcriber = _parse_transcriber_from_filename(p.name)
    return FileMetadata(
        file_path=path,
        source_type="community_midi",
        bucket_origin=bucket_origin,
        genre_tag="trance",
        transcriber=transcriber,
        data_quality="full",
    )


# Common transcriber-attribution conventions in community MIDI archives:
#   "song name (by transcriber).mid"
#   "song name [transcribed by transcriber].mid"
#   "song name - transcribed by transcriber.mid"
#   "song_name_by_transcriber.mid"
_TRANSCRIBER_PATTERNS = [
    re.compile(r"\(by\s+([^)]+)\)\s*$", re.IGNORECASE),
    re.compile(r"\[(?:transcribed\s+by|by)\s+([^\]]+)\]\s*$", re.IGNORECASE),
    re.compile(r"-\s*transcribed\s+by\s+([^.]+?)\s*$", re.IGNORECASE),
]


def _parse_transcriber_from_filename(filename: str) -> str | None:
    stem = Path(filename).stem
    for pat in _TRANSCRIBER_PATTERNS:
        m = pat.search(stem)
        if m:
            return m.group(1).strip()
    return None


def _extract_nitonia_template(path: str) -> FileMetadata:
    """Nitonia template metadata. Parses the filename for key/BPM/genre via
    the "NITONIA - {Name} {Key}{mode}? {BPM}bpm [{Genre} Template]" convention.

    Genre resolution priority:
      1. Filename bracket suffix → NITONIA_BRACKET_TO_TAG
      2. Production Suite folder → NITONIA_SUITE_TO_TAG
      3. "Taste of Nitonia" bucket → "_pending" (post-parse detection in als_extractor)
    """
    p = Path(path)
    rel = path.split(_NITONIA_MARKER, 1)[1]
    rel_parts = [r for r in rel.split("/") if r]
    # rel_parts[0] = "Production Suites" or "Templates"
    # rel_parts[1] = suite/template folder name
    bucket_origin = rel_parts[1] if len(rel_parts) > 1 else (rel_parts[0] if rel_parts else None)

    md = FileMetadata(
        file_path=path,
        source_type="nitonia_template",
        bucket_origin=bucket_origin,
        genre_tag=None,
        data_quality="full",
    )

    # Filename parse for key/BPM/genre bracket
    m = _NITONIA_FILENAME_RE.match(p.name)
    if m:
        key_letter = m.group("key")
        mode_raw   = (m.group("mode") or "").lower()
        mode_norm  = {"min": "minor", "m": "minor", "maj": "major"}.get(mode_raw)
        md.detected_key = f"{key_letter} {mode_norm}" if mode_norm else key_letter
        bpm_str = m.group("bpm")
        if bpm_str:
            try:
                md.bpm_hint = float(bpm_str)
            except ValueError:
                pass
        md.track_hint = (m.group("name") or "").strip().title()

        # 1. Filename bracket suffix wins — most reliable signal
        bracket = (m.group("genre_bracket") or "").strip()
        if bracket in NITONIA_BRACKET_TO_TAG:
            md.genre_tag = NITONIA_BRACKET_TO_TAG[bracket]
            return md

    # 2. Production Suite folder fallback
    if bucket_origin in NITONIA_SUITE_TO_TAG:
        md.genre_tag = NITONIA_SUITE_TO_TAG[bucket_origin]
        return md

    # 3. "Taste of Nitonia (Free)" or any other unrecognized bucket: defer
    #    to post-parse genre detection in als_extractor (same path as owned).
    md.genre_tag = "_pending"
    return md
