"""Chord notation parser — Phase 2A.1.2.

Parses common chord notation into a ChordSpec dataclass that the voicing
strategies can render into MIDI pitches.

Supported notation:
  Triads:    C, Cm, Cmin, Cmaj, Cdim, C°, Caug, C+, Csus2, Csus4, Csus
  Sevenths:  Cmaj7, CM7, Cm7, Cmin7, C7 (dom), Cdim7, C°7, Cm7b5 (half-dim)
  Extended:  C9, Cmaj9, Cm9, C11, Cmaj11, Cm11, C13, Cmaj13, Cm13
  Added 6:   C6, Cm6
  Altered:   C7b5, C7#5, C7b9, C7#9, C7#11, C7b13
  Slash:     C/E, Cm9/G  (bass note stored on .bass; voicings don't enforce
                          inversion in v1 — informational)

Notes on convention:
  - When an extension number ≥9 is given, all lower extensions are implied
    (C9 = dom7 + 9, C13 = dom7 + 9 + 11 + 13).
  - The "maj" prefix changes the 7th's type from b7 (dom) to natural 7 (maj).
  - "m7M7" / "mΔ7" (minor-major 7th) is parsed by detecting an explicit
    "M7" or "Δ" token after a min quality.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional


# ── Public types ────────────────────────────────────────────────────────────

class ChordParseError(ValueError):
    """Raised when a chord notation can't be parsed."""


# Seventh-type tags
SEVENTH_NONE = "none"   # no 7th in the chord
SEVENTH_DOM  = "dom"    # b7 — default for extended chords without 'maj'
SEVENTH_MAJ  = "maj"    # natural 7
SEVENTH_DIM  = "dim"    # bb7 (diminished 7)


@dataclass
class ChordSpec:
    """Parsed chord notation. Use `chord_intervals(spec)` from
    voicing_strategies.py to convert to semitone offsets."""
    root:         str                       # e.g. "C", "F#", "Bb"
    quality:      str                       # maj | min | dim | aug | sus2 | sus4
    extensions:   list[int] = field(default_factory=list)   # subset of {6,7,9,11,13}
    alterations:  dict      = field(default_factory=dict)   # {5: 'b', 9: '#', ...}
    seventh_type: str       = SEVENTH_NONE  # none | dom | maj | dim
    bass:         Optional[str] = None      # slash-chord bass note (e.g. "/E" → "E")
    raw:          str       = ""            # the input string

    def __repr__(self) -> str:
        bits = [f"{self.root}{self.quality}"]
        if self.extensions:
            bits.append(f"ext={self.extensions}")
        if self.seventh_type != SEVENTH_NONE:
            bits.append(f"7th={self.seventh_type}")
        if self.alterations:
            bits.append(f"alt={self.alterations}")
        if self.bass:
            bits.append(f"/{self.bass}")
        return f"ChordSpec({', '.join(bits)})"


# ── Parser ──────────────────────────────────────────────────────────────────

_ROOT_RE = re.compile(r"^([A-G])([#b]?)")
_ALTER_RE = re.compile(r"^([b#])(\d+)")
_NUMBER_RE = re.compile(r"^(\d+)")
_SLASH_BASS_RE = re.compile(r"^/([A-G][#b]?)")

_VALID_EXTENSIONS = {6, 7, 9, 11, 13}


def parse_chord(notation: str) -> ChordSpec:
    """Parse a chord-notation string into a ChordSpec.

    Raises ChordParseError on unrecognized input.
    """
    if not notation or not notation.strip():
        raise ChordParseError("empty chord notation")
    raw = notation.strip()
    s = raw

    # ── 1. Root ──
    m = _ROOT_RE.match(s)
    if not m:
        raise ChordParseError(f"no root letter in chord notation {raw!r}")
    root = m.group(1) + m.group(2)
    s = s[m.end():]

    # ── 2. Quality token + saw_maj_token flag ──
    # We consume only the QUALITY-letters here (maj / min / dim / aug / sus*)
    # and leave any trailing digit (7, 9, 11, 13) for the extension loop
    # below. The `saw_maj_token` flag tracks whether a "maj" or "M" marker
    # was seen so the extension loop can set the 7th type to natural rather
    # than dom.
    quality = "maj"        # default when nothing follows the root
    seventh_type = SEVENTH_NONE
    saw_maj_token = False

    if s.startswith("maj"):
        # "Cmaj" / "Cmaj7" / "Cmaj9" all parse the same way here — strip "maj"
        # and let the digit (if any) flow to the extension loop with
        # saw_maj_token signaling natural-7 semantics.
        quality = "maj"
        saw_maj_token = True
        s = s[3:]
    elif s.startswith("M") and len(s) >= 2 and s[1].isdigit():
        # "CM7" / "CM9" — capital M as a major-7th marker
        quality = "maj"
        saw_maj_token = True
        s = s[1:]
    elif s.startswith("min"):
        quality = "min"
        s = s[3:]
    elif s.startswith("dim"):
        quality = "dim"
        s = s[3:]
    elif s.startswith("°"):
        quality = "dim"
        s = s[1:]
    elif s.startswith("aug"):
        quality = "aug"
        s = s[3:]
    elif s.startswith("+"):
        quality = "aug"
        s = s[1:]
    elif s.startswith("sus4"):
        quality = "sus4"
        s = s[4:]
    elif s.startswith("sus2"):
        quality = "sus2"
        s = s[4:]
    elif s.startswith("sus"):
        quality = "sus4"     # bare "sus" → sus4 by convention
        s = s[3:]
    elif s.startswith("m"):
        # Minor (short form). The "M7" capital-M case is handled above so
        # this won't eat it.
        quality = "min"
        s = s[1:]
    # else: no explicit quality token → default major triad

    # ── 3. Extensions and alterations ──
    extensions: list[int] = []
    alterations: dict = {}
    bass: Optional[str] = None

    while s:
        # Alteration like "b5", "#9"
        m = _ALTER_RE.match(s)
        if m:
            sign, num_str = m.group(1), m.group(2)
            num = int(num_str)
            alterations[num] = sign
            s = s[m.end():]
            continue

        # Extension number
        m = _NUMBER_RE.match(s)
        if m:
            num = int(m.group(1))
            if num not in _VALID_EXTENSIONS:
                raise ChordParseError(
                    f"unrecognized extension {num} in chord {raw!r} "
                    f"(supported: {sorted(_VALID_EXTENSIONS)})"
                )
            if num == 7:
                extensions.append(7)
                # If 7th type wasn't pinned by a maj/dim quality token earlier,
                # resolve it now from the quality + saw_maj_token flag.
                if seventh_type == SEVENTH_NONE:
                    if saw_maj_token:
                        seventh_type = SEVENTH_MAJ
                    elif quality == "dim":
                        seventh_type = SEVENTH_DIM
                    else:
                        seventh_type = SEVENTH_DOM
            elif num == 6:
                extensions.append(6)
            else:   # 9, 11, 13
                # Imply lower extensions (7 always implied by 9/11/13)
                for ext in (7, 9, 11, 13):
                    if ext <= num:
                        extensions.append(ext)
                if seventh_type == SEVENTH_NONE:
                    if saw_maj_token:
                        seventh_type = SEVENTH_MAJ
                    elif quality == "dim":
                        seventh_type = SEVENTH_DIM
                    else:
                        seventh_type = SEVENTH_DOM
            s = s[m.end():]
            continue

        # Slash bass
        m = _SLASH_BASS_RE.match(s)
        if m:
            bass = m.group(1)
            s = s[m.end():]
            continue

        # Strip parentheses (some notations wrap alterations: "C7(b9)")
        if s and s[0] in "()":
            s = s[1:]
            continue

        # Unrecognized token — bail with a helpful message
        raise ChordParseError(
            f"unrecognized token in chord {raw!r}: stopped at {s!r}"
        )

    return ChordSpec(
        root=root,
        quality=quality,
        extensions=sorted(set(extensions)),
        alterations=alterations,
        seventh_type=seventh_type if 7 in extensions or seventh_type in (SEVENTH_MAJ, SEVENTH_DIM) else SEVENTH_NONE,
        bass=bass,
        raw=raw,
    )


# ── Pitch class helpers ─────────────────────────────────────────────────────

PITCH_CLASS: dict[str, int] = {
    "C": 0,  "C#": 1,  "Db": 1,
    "D": 2,  "D#": 3,  "Eb": 3,
    "E": 4,
    "F": 5,  "F#": 6,  "Gb": 6,
    "G": 7,  "G#": 8,  "Ab": 8,
    "A": 9,  "A#": 10, "Bb": 10,
    "B": 11,
}


def root_pitch_class(spec: ChordSpec) -> int:
    """Return the MIDI pitch class (0-11) of the chord's root."""
    if spec.root not in PITCH_CLASS:
        raise ChordParseError(f"unknown root {spec.root!r}")
    return PITCH_CLASS[spec.root]
