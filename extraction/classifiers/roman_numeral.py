"""Chord string → roman numeral relative to a key.

Heuristic v1: parse the chord string for (root, quality), compute scale degree
from root vs key root, render as uppercase (major-family) or lowercase
(minor-family) numeral with the appropriate suffix.

Doesn't try to be a music-theory textbook. Handles the chord vocabulary
emitted by als_parser._match_chord — that's the set we actually see in
extraction output.

Examples (key=C, scale=Major):
    "C"     → "I"
    "Dm"    → "ii"
    "G7"    → "V7"
    "Am"    → "vi"
    "Bdim"  → "vii°"

Examples (key=A, scale=Minor):
    "Am"    → "i"
    "F"     → "VI"
    "G"     → "VII"
    "Em"    → "v"
    "Edom7" → "V7"   (raised 7th → dominant on V)
"""

from __future__ import annotations

import re
from typing import Optional


_PITCH_TO_PC = {
    "C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3,
    "E": 4, "F": 5, "F#": 6, "Gb": 6, "G": 7, "G#": 8, "Ab": 8,
    "A": 9, "A#": 10, "Bb": 10, "B": 11,
}

_ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII"]

# Map scale-degree (0-6) to whether it's "major-by-default" in major key /
# "minor-by-default" in minor key. Used to decide casing for ambiguous cases.
_MAJOR_KEY_DEGREE_QUALITY = ["maj", "min", "min", "maj", "maj", "min", "dim"]
_MINOR_KEY_DEGREE_QUALITY = ["min", "dim", "maj", "min", "min", "maj", "maj"]

# Chord-suffix parsing — strip a known suffix to recover the chord quality.
# Order matters: longer suffixes first so "maj7" wins over "maj".
_SUFFIX_TO_QUALITY: list[tuple[str, str]] = [
    ("maj7",  "maj7"),
    ("maj9",  "maj9"),
    ("m11",   "min11"),
    ("m9",    "min9"),
    ("m7",    "min7"),
    ("dim7",  "dim7"),
    ("dim",   "dim"),
    ("aug",   "aug"),
    ("sus2",  "sus2"),
    ("sus4",  "sus4"),
    ("dom7",  "dom7"),
    ("dom9",  "dom9"),
    ("9",     "dom9"),
    ("7",     "dom7"),
    ("m",     "min"),
    ("",      "maj"),     # bare root = major
]

# Roman-numeral suffixes per quality. We keep these short so the database
# can store them inline without bloating progressions_json.
_QUALITY_ROMAN_SUFFIX = {
    "maj":   "",
    "min":   "",
    "dim":   "°",
    "aug":   "+",
    "sus2":  "sus2",
    "sus4":  "sus4",
    "maj7":  "maj7",
    "min7":  "7",
    "dom7":  "7",
    "dim7":  "°7",
    "maj9":  "maj9",
    "min9":  "9",
    "dom9":  "9",
    "min11": "11",
}

# Whether the chord's roman numeral should be uppercase (major-family root
# triad) or lowercase (minor-family root triad). Doesn't depend on key.
_QUALITY_IS_MAJOR_FAMILY = {
    "maj":   True,
    "aug":   True,
    "sus2":  True,    # ambiguous — treat as major
    "sus4":  True,
    "maj7":  True,
    "dom7":  True,
    "dom9":  True,
    "maj9":  True,
    "min":   False,
    "dim":   False,
    "min7":  False,
    "dim7":  False,
    "min9":  False,
    "min11": False,
}


_ROOT_RE = re.compile(r"^([A-G][#b]?)")


def parse_chord(chord_str: str) -> tuple[Optional[int], Optional[str]]:
    """Return (root_pc, quality) for a chord string. Returns (None, None) when
    we can't parse it (e.g. '?', '', or anything not matching the expected
    pattern from the extraction pipeline)."""
    if not chord_str or chord_str in ("?", "N", "None"):
        return None, None
    m = _ROOT_RE.match(chord_str)
    if not m:
        return None, None
    root_name = m.group(1)
    root_pc = _PITCH_TO_PC.get(root_name)
    if root_pc is None:
        return None, None
    rest = chord_str[len(root_name):]
    for suffix, quality in _SUFFIX_TO_QUALITY:
        if rest == suffix or (suffix and rest.startswith(suffix)):
            return root_pc, quality
    return root_pc, "maj"   # unknown suffix → treat as major triad


def chord_to_roman(chord_str: str, key_pc: int, scale: str) -> Optional[str]:
    """Convert chord_str to a roman-numeral string relative to (key_pc, scale).

    Returns None when the chord can't be parsed.

    `scale` is one of als_parser's scale names: Major | Minor | Dorian |
    Phrygian | Mixolydian. The dorian/phrygian/mixolydian cases reuse the
    minor-key degree quality table, since the only thing that matters for
    casing is the natural minor scaffold.
    """
    root_pc, quality = parse_chord(chord_str)
    if root_pc is None or quality is None:
        return None

    interval = (root_pc - key_pc) % 12
    # Map semitone interval back to a scale degree. We use the major scale
    # for major keys, natural minor for everything else, and append accidental
    # markers for chromatic roots.
    if scale == "Major":
        scale_pcs = [0, 2, 4, 5, 7, 9, 11]
        default_qualities = _MAJOR_KEY_DEGREE_QUALITY
    else:
        scale_pcs = [0, 2, 3, 5, 7, 8, 10]
        default_qualities = _MINOR_KEY_DEGREE_QUALITY

    degree = None
    accidental = ""
    for i, pc in enumerate(scale_pcs):
        if interval == pc:
            degree = i
            break
        if interval == (pc - 1) % 12:
            degree = i
            accidental = "b"
            break
        if interval == (pc + 1) % 12 and i < 6 and interval != scale_pcs[i + 1]:
            degree = i
            accidental = "#"
            break
    if degree is None:
        return None

    numeral = _ROMAN[degree]
    is_major_family = _QUALITY_IS_MAJOR_FAMILY.get(quality, True)
    if not is_major_family:
        numeral = numeral.lower()
    return f"{accidental}{numeral}{_QUALITY_ROMAN_SUFFIX.get(quality, '')}"


def detect_dominant_resolution(roman_progression: list[str]) -> bool:
    """True if V/V7/V9 → I/i appears anywhere in the progression."""
    if len(roman_progression) < 2:
        return False
    for a, b in zip(roman_progression, roman_progression[1:]):
        a_root = a.lstrip("#b").rstrip("7°+").rstrip("9").rstrip("maj").rstrip("sus2").rstrip("sus4").rstrip("11")
        b_root = b.lstrip("#b").rstrip("7°+").rstrip("9").rstrip("maj").rstrip("sus2").rstrip("sus4").rstrip("11")
        if a_root.upper() == "V" and b_root.upper() in ("I",):
            return True
    return False


def modal_color(key_pc: int, scale: str, pitch_class_pool: set[int]) -> str:
    """Classify the modal color from the project's pitch-class pool.

    Heuristic:
      - presence of the lowered 2nd (b2) → phrygian
      - presence of the raised 4th (#4)  → lydian
      - presence of the raised 6th in a minor key → dorian
      - presence of the major 3rd in a minor key → harmonic_minor (raised 7 also
        gets folded here for v1; refine in Step 4)
      - scale=='Major' → major
      - otherwise → natural_minor
    """
    if key_pc is None or key_pc < 0:
        return "unknown"
    rel = {(pc - key_pc) % 12 for pc in pitch_class_pool}

    if 1 in rel and 2 not in rel:
        return "phrygian"
    if 6 in rel and 5 not in rel:
        return "lydian"
    if scale != "Major":
        if 9 in rel and 8 not in rel:    # raised 6 (M6 over minor)
            return "dorian"
        if 4 in rel and 3 not in rel:    # raised 3 (M3 over minor)
            return "harmonic_minor"
    if scale == "Major":
        return "major"
    return "natural_minor"
