"""Roman numeral progression → bass-note name list.

Parses strings like "i-VI-VII" (in G minor) into ["G", "Eb", "F"]. Used by
BassGenerator to translate knowledge-base progression patterns into per-bar
bass roots.

Supported notation:
  - Roman numerals I through VII (upper or lowercase)
  - Optional leading "b" or "#" alteration ("bVII" → flat-7)
  - Quality / extension suffixes are stripped and ignored for bass purposes
    (the bass note is the chord root regardless of quality):
      "i11"     → degree 1 (root)
      "VImaj9"  → degree 6
      "vi°"     → degree 6
  - Hyphen-separated bars: "i-VI-VII-i" yields four roots

Mode awareness:
  - Major keys use the major scale [0,2,4,5,7,9,11]
  - Minor keys use natural minor [0,2,3,5,7,8,10]
  - Modal contexts default to minor scale (most TRAX content)

Enharmonic spelling: minor-key bass notes are spelled with flats
(Eb not D#, Bb not A#) per producer convention. Major keys use sharps.
"""

from __future__ import annotations

import re
from typing import Optional

from generators.chord_parser import PITCH_CLASS


# ── Pitch-class → note-name mappings ───────────────────────────────────────

_PC_TO_NAME_FLATS  = ["C", "Db", "D", "Eb", "E", "F",
                      "Gb", "G", "Ab", "A", "Bb", "B"]
_PC_TO_NAME_SHARPS = ["C", "C#", "D", "D#", "E", "F",
                      "F#", "G", "G#", "A", "A#", "B"]

# Scale intervals (semitones from tonic) for the two modes we care about
SCALE_INTERVALS: dict[str, list[int]] = {
    "major": [0, 2, 4, 5, 7, 9, 11],
    "minor": [0, 2, 3, 5, 7, 8, 10],
}


# ── Roman numeral parsing ──────────────────────────────────────────────────

# Order matters: regex alternation picks the FIRST match, not the longest.
# Longer numerals must come before their prefixes ("vii" before "vi" before "v").
_ROMAN_RE = re.compile(
    r"^(?P<alt>[b#]?)(?P<degree>vii|VII|vi|VI|v|V|iv|IV|iii|III|ii|II|i|I)",
)

_ROMAN_TO_DEGREE = {
    "i":   1, "ii":  2, "iii": 3, "iv":  4, "v":   5, "vi":  6, "vii": 7,
    "I":   1, "II":  2, "III": 3, "IV":  4, "V":   5, "VI":  6, "VII": 7,
}


# ── Key string parsing ─────────────────────────────────────────────────────

_KEY_RE = re.compile(
    r"^(?P<letter>[A-G])(?P<accidental>[#b]?)\s*"
    r"(?P<mode>minor|major|min|maj|m)?$",
    re.IGNORECASE,
)


def _parse_key(key: str) -> tuple[str, str]:
    """Returns (root_letter_with_accidental, mode) where mode is "minor"
    or "major". Defaults to "major" when mode unspecified."""
    m = _KEY_RE.match((key or "").strip())
    if not m:
        return key, "major"
    letter = m.group("letter").upper() + (m.group("accidental") or "")
    mode_raw = (m.group("mode") or "major").lower()
    if mode_raw in ("min", "m"):
        mode = "minor"
    elif mode_raw == "maj":
        mode = "major"
    else:
        mode = mode_raw
    return letter, mode


def parse_roman_to_degree(roman: str) -> Optional[tuple[int, str]]:
    """Parse one roman numeral chunk → (scale_degree, alteration).

    Returns None when no roman numeral is recognized.

    Examples:
        "i"        → (1, "")
        "VI"       → (6, "")
        "bVII"     → (7, "b")
        "VImaj9"   → (6, "")    (extension stripped)
        "vi°"      → (6, "")
        "#iv"      → (4, "#")
    """
    if not roman:
        return None
    m = _ROMAN_RE.match(roman.strip())
    if not m:
        return None
    degree = _ROMAN_TO_DEGREE.get(m.group("degree"))
    if degree is None:
        return None
    return degree, (m.group("alt") or "")


def roman_to_bass_note(roman: str, key: str) -> Optional[str]:
    """Convert ONE roman numeral chunk to a note name in the given key.
    Returns None when the roman can't be parsed.

    Examples:
        roman_to_bass_note("i",   "G minor") → "G"
        roman_to_bass_note("VI",  "G minor") → "Eb"
        roman_to_bass_note("VII", "G minor") → "F"
        roman_to_bass_note("V",   "C major") → "G"
    """
    parsed = parse_roman_to_degree(roman)
    if parsed is None:
        return None
    degree, alt = parsed

    key_letter, mode = _parse_key(key)
    if key_letter not in PITCH_CLASS:
        return None
    root_pc = PITCH_CLASS[key_letter]

    scale = SCALE_INTERVALS.get(mode, SCALE_INTERVALS["major"])
    interval = scale[degree - 1]
    if alt == "b":
        interval -= 1
    elif alt == "#":
        interval += 1
    target_pc = (root_pc + interval) % 12

    # Spelling convention: the alteration drives the spelling when present
    # (bVII → Bb, #IV → F#). Otherwise default by mode (minor → flats,
    # major → sharps).
    if alt == "b":
        name_map = _PC_TO_NAME_FLATS
    elif alt == "#":
        name_map = _PC_TO_NAME_SHARPS
    elif mode == "minor":
        name_map = _PC_TO_NAME_FLATS
    else:
        name_map = _PC_TO_NAME_SHARPS
    return name_map[target_pc]


def chord_progression_to_bass_roots(progression: str, key: str) -> list[str]:
    """Parse a hyphen-separated roman numeral progression into a list of
    bass note names. Unrecognized chunks are skipped silently with a
    placeholder of the key root (so the bass line still emits notes when
    the KB has an oddly-formatted progression).

    Example:
        chord_progression_to_bass_roots("i-VI-VII-i", "G minor")
        → ["G", "Eb", "F", "G"]
    """
    if not progression:
        return []
    key_letter, _mode = _parse_key(key)
    chunks = [c.strip() for c in progression.split("-") if c.strip()]
    out: list[str] = []
    for chunk in chunks:
        bass = roman_to_bass_note(chunk, key)
        out.append(bass if bass is not None else key_letter)
    return out
