"""MelodyDirection — Phase 2A.1.4 (final scope).

Produces structured PROSE direction for melody-related roadmap actions.
Per ADR-018, melody generation in TRAX v1 does not produce MIDI files;
instead, it produces specific, actionable creative direction grounded
in TRAX's analytical capabilities.

The three modes:

  variation   user has a melody, wants alternatives that keep its character
  reimagine   user has a melody, wants a fresh take that nods to the source
  new         user has chord/bass laid down, wants direction on a new lead

For each mode, output contains:
  - headline             a short, scannable summary line
  - detailed_direction   a full creative-direction paragraph
  - key_decisions        bulleted production decisions the producer makes
  - musical_targets      structured targets (key, contour, range, density, …)
  - example_phrase       optional textual sketch of a possible phrase
  - genre_context        why this approach fits the detected genre

Producers apply their craft to *write* the melody from this direction.
TRAX is the co-producer giving notes, not the AI that finishes the track.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Optional, Sequence

from generators.chord_parser         import PITCH_CLASS
from generators.generation_context   import GenerationContext, KNOWN_GENRES
from generators.genre_melody_rules   import (
    CONTOUR_SHAPES, get_genre_melody_rules,
)
from generators.harmonic_respect     import parse_key_string
from generators.source_melody_parser import MelodyAnalysis, parse_source_melody


logger = logging.getLogger(__name__)


MODE_VARIATION = "variation"
MODE_REIMAGINE = "reimagine"
MODE_NEW       = "new"
ALL_MODES = (MODE_VARIATION, MODE_REIMAGINE, MODE_NEW)


class MelodyDirectionError(ValueError):
    """Raised when a direction request can't be served (missing source,
    unsupported mode, etc.)."""


# ── Response dataclass ─────────────────────────────────────────────────────

@dataclass
class DirectionResponse:
    headline:           str
    detailed_direction: str
    key_decisions:      list[str]
    musical_targets:    dict
    genre_context:      str
    mode:               str
    example_phrase:     Optional[str] = None
    source_analysis:    Optional[dict] = None    # populated for variation/reimagine

    def to_dict(self) -> dict:
        """Serializable form for sending to the frontend / analyzer pipeline."""
        return {
            "headline":           self.headline,
            "detailed_direction": self.detailed_direction,
            "key_decisions":      list(self.key_decisions),
            "musical_targets":    dict(self.musical_targets),
            "genre_context":      self.genre_context,
            "mode":               self.mode,
            "example_phrase":     self.example_phrase,
            "source_analysis":    dict(self.source_analysis) if self.source_analysis else None,
        }


# ── Module-level vocabulary ────────────────────────────────────────────────

_SCALE_DEGREE_NAMES = {
    1: "root", 2: "2nd", 3: "3rd", 4: "4th",
    5: "5th", 6: "6th", 7: "7th",
}

_CONTOUR_PHRASING = {
    "arch":                       "an arch shape — climb to a peak around the midpoint, then descend",
    "ascending":                  "a sustained ascent across the phrase",
    "descending":                 "a sustained descent across the phrase",
    "ascending_with_resolution":  "ascending energy that resolves down at the cadence",
    "descending_with_anticipation": "descending motion with an upward lift on the last note",
    "plateau":                    "near-flat contour — pitch variety stays small",
    "valley":                     "dip down through the middle, return to the starting register",
    "zigzag":                     "constant up-down motion — direction reversals every 1-2 notes",
    "wave":                       "two clear peaks separated by a dip — undulating motion",
    "leap_based":                 "wide intervallic leaps (4ths, 5ths, octaves) instead of stepwise motion",
}

_DENSITY_PHRASING = {
    "sparse": "leave space — 4-6 notes per bar is plenty, let the rhythm section breathe",
    "medium": "8th-note density on average — keep the line conversational, not busy",
    "dense":  "16th-note density when it serves the line — fast leads carry a drop forward",
}

_DURATION_STYLE_PHRASING = {
    "staccato": "short, punchy notes — separation matters more than legato",
    "legato":   "long sustained notes that breathe into each other",
    "blended":  "mix sustained notes (anchors) with shorter passing tones",
}


def _article(word: str) -> str:
    """English indefinite article — 'an' before vowel-sound words, 'a' otherwise.
    Good enough for our vocabulary; not a universal rule."""
    return "an" if word and word[0].lower() in "aeiou" else "a"


# ── Public API ─────────────────────────────────────────────────────────────

class MelodyDirection:
    """Generates structured prose direction for melody roadmap actions.

    No filesystem side effects, no I/O beyond reading the genre rule table.
    Safe to call in a request-handling path.
    """

    def __init__(self) -> None:
        pass

    def generate_direction(self,
                            context: GenerationContext,
                            *,
                            mode: str = MODE_NEW,
                            source_melody: Optional[Sequence] = None,
                            source_melody_analysis: Optional[dict] = None,
                            chord_progression: Optional[list] = None,
                            length_bars: int = 4,
                            ) -> DirectionResponse:
        """Produce a DirectionResponse for the given mode + context.

        Args:
          context:                GenerationContext (user_key, user_bpm, genre, section)
          mode:                   'variation' | 'reimagine' | 'new'
          source_melody:          NoteEvent-like list (required for variation/reimagine)
          source_melody_analysis: pre-computed MelodyAnalysis dict — if supplied,
                                  we use it instead of re-parsing source_melody.
                                  Allows the analyzer to ship analysis directly.
          chord_progression:      optional list of chord-name strings (per bar)
          length_bars:            typically 4 or 8
        """
        if mode not in ALL_MODES:
            raise MelodyDirectionError(
                f"unknown mode {mode!r}, expected one of {ALL_MODES}"
            )
        if mode in (MODE_VARIATION, MODE_REIMAGINE):
            if source_melody is None and not source_melody_analysis:
                raise MelodyDirectionError(
                    f"{mode} mode requires source_melody or source_melody_analysis"
                )

        rules = get_genre_melody_rules(context.detected_genre)
        analysis = self._resolve_analysis(source_melody, source_melody_analysis)

        targets = self._build_musical_targets(
            context=context, rules=rules, mode=mode,
            analysis=analysis, length_bars=length_bars,
            chord_progression=chord_progression,
        )

        if mode == MODE_VARIATION:
            response = self._direction_variation(context, rules, analysis, targets,
                                                   length_bars, chord_progression)
        elif mode == MODE_REIMAGINE:
            response = self._direction_reimagine(context, rules, analysis, targets,
                                                   length_bars, chord_progression)
        else:
            response = self._direction_new(context, rules, targets,
                                             length_bars, chord_progression)

        if analysis is not None and mode != MODE_NEW:
            response.source_analysis = self._analysis_to_dict(analysis)
        return response

    # ── Analysis handling ──────────────────────────────────────────────

    @staticmethod
    def _resolve_analysis(source_melody, source_melody_analysis) -> Optional[MelodyAnalysis]:
        if source_melody_analysis:
            return MelodyDirection._analysis_from_dict(source_melody_analysis)
        if source_melody:
            return parse_source_melody(source_melody)
        return None

    @staticmethod
    def _analysis_from_dict(d: dict) -> MelodyAnalysis:
        return MelodyAnalysis(
            contour_shape=d.get("contour_shape", "arch"),
            rhythm_skeleton=d.get("rhythm_skeleton", []),
            pitch_range=tuple(d.get("pitch_range", (60, 60))),
            average_velocity=int(d.get("average_velocity", 95)),
            motivic_seed=list(d.get("motivic_seed", [])),
            note_count=int(d.get("note_count", 0)),
            avg_pitch=d.get("avg_pitch"),
            pitch_trajectory=list(d.get("pitch_trajectory", [])),
        )

    @staticmethod
    def _analysis_to_dict(a: MelodyAnalysis) -> dict:
        return {
            "contour_shape":    a.contour_shape,
            "note_count":       a.note_count,
            "pitch_range":      list(a.pitch_range),
            "average_velocity": a.average_velocity,
            "motivic_seed":     list(a.motivic_seed),
            "avg_pitch":        a.avg_pitch,
        }

    # ── Musical targets ─────────────────────────────────────────────────

    def _build_musical_targets(self, *, context, rules, mode, analysis,
                                 length_bars, chord_progression) -> dict:
        root_letter, mode_label, _ = parse_key_string(context.user_key)
        root_pc = PITCH_CLASS.get(root_letter, 0)
        target_octave = self._suggested_octave(rules)
        starting_degree = self._suggested_starting_degree(mode)
        starting_pc = self._scale_degree_to_pc(root_pc, mode_label, starting_degree)

        targets = {
            "key":                context.user_key,
            "key_root":           root_letter,
            "mode":               mode_label,
            "starting_degree":    starting_degree,
            "starting_note_name": self._pc_to_name(starting_pc),
            "starting_octave_hint": target_octave,
            "chromaticism_level": rules["chromaticism_level"],
            "preferred_contours": list(rules["preferred_contours"].keys()),
            "primary_contour":    self._top_contour(rules),
            "melody_range":       list(rules["melody_range"]),
            "rhythmic_density":   rules["rhythmic_density"],
            "syncopation":        rules["syncopation"],
            "duration_style":     rules["duration_style"],
            "velocity_baseline":  rules["velocity_baseline"],
            "length_bars":        length_bars,
            "bpm":                context.user_bpm,
            "section":            context.section,
        }
        if chord_progression:
            targets["chord_progression"] = list(chord_progression)
        if analysis:
            targets["source_contour"]     = analysis.contour_shape
            targets["source_note_count"]  = analysis.note_count
            targets["source_pitch_range"] = list(analysis.pitch_range)
        return targets

    @staticmethod
    def _suggested_octave(rules: dict) -> int:
        """Pick a sensible octave for the starting note based on melody_range."""
        lo, hi = rules["melody_range"]
        mid = (lo + hi) // 2
        return mid // 12 - 1  # MIDI octave (C-1 = 0)

    @staticmethod
    def _suggested_starting_degree(mode: str) -> int:
        """Per ADR-018 prose — direction-style starting-note suggestions.
        Variation tends to root (preserve source feel); reimagine often
        starts on the 5th for color; new mode is open but root is the
        relatable default."""
        if mode == MODE_REIMAGINE:
            return 5
        return 1

    @staticmethod
    def _scale_degree_to_pc(root_pc: int, mode_label: str, degree: int) -> int:
        """Convert a 1-indexed scale degree to a pitch class given root + mode."""
        if mode_label == "minor":
            intervals = [0, 2, 3, 5, 7, 8, 10]
        else:
            intervals = [0, 2, 4, 5, 7, 9, 11]
        idx = max(0, min(6, degree - 1))
        return (root_pc + intervals[idx]) % 12

    @staticmethod
    def _pc_to_name(pc: int) -> str:
        names = ["C", "C#", "D", "Eb", "E", "F",
                  "F#", "G", "Ab", "A", "Bb", "B"]
        return names[pc % 12]

    @staticmethod
    def _top_contour(rules: dict) -> str:
        contours = rules["preferred_contours"]
        return max(contours, key=contours.get)

    # ── Mode-specific direction text ────────────────────────────────────

    def _direction_new(self, context, rules, targets,
                         length_bars, chord_progression) -> DirectionResponse:
        primary_contour = targets["primary_contour"]
        start_name = targets["starting_note_name"]
        density = rules["rhythmic_density"]
        duration_style = rules["duration_style"]
        chromaticism = rules["chromaticism_level"]

        headline = (
            f"Write a {length_bars}-bar lead in {targets['key']} — "
            f"start on the {_SCALE_DEGREE_NAMES[targets['starting_degree']]} "
            f"({start_name}), {primary_contour.replace('_', ' ')} contour"
        )

        chord_clause = ""
        if chord_progression:
            chord_clause = (
                f" The harmony moves through {', '.join(chord_progression)} — "
                f"land on chord tones on beats 1 and 3 of each bar so the "
                f"lead sits with the changes."
            )

        contour_human = primary_contour.replace('_', ' ')
        detailed = (
            f"For this {context.detected_genre.replace('_', ' ')} drop in "
            f"{targets['key']} at {context.user_bpm} BPM, "
            f"{_article(contour_human)} {contour_human} "
            f"works well: {_CONTOUR_PHRASING.get(primary_contour, primary_contour)}. "
            f"Start the phrase on the {_SCALE_DEGREE_NAMES[targets['starting_degree']]} "
            f"({start_name}) — it anchors the listener before you move. "
            f"Density target: {_DENSITY_PHRASING.get(density, density)}. "
            f"Note style: {_DURATION_STYLE_PHRASING.get(duration_style, duration_style)}."
            f"{chord_clause} "
            f"Chromaticism {chromaticism * 100:.0f}% — "
            f"{'mostly diatonic with rare passing tones' if chromaticism < 0.2 else 'a few chromatic passing notes are welcome'}."
        )

        key_decisions = [
            f"Pick a register inside MIDI {targets['melody_range'][0]}–{targets['melody_range'][1]} "
            f"(roughly {self._midi_to_octave_name(targets['melody_range'][0])} to "
            f"{self._midi_to_octave_name(targets['melody_range'][1])}).",
            f"Lock the starting note to {start_name} for relatability "
            f"(the {_SCALE_DEGREE_NAMES[targets['starting_degree']]} of {targets['key']}).",
            f"Phrase shape: {primary_contour.replace('_', ' ')} — "
            f"the peak/valley should land on a strong beat, not an offbeat.",
            f"Rhythmic density: {density}. Syncopation ~{int(rules['syncopation'] * 100)}% "
            f"(higher = more off-beat character).",
            "Save the most expressive note for bar 7 or 8 — that's the resolution point.",
        ]
        if chord_progression:
            key_decisions.insert(2,
                f"On each chord ({', '.join(chord_progression)}), the lead's "
                f"strong-beat note should be a chord tone — that's the contract "
                f"with the rhythm section.")

        example_phrase = self._sketch_example_phrase(
            start_name=start_name,
            primary_contour=primary_contour,
            length_bars=length_bars,
            density=density,
        )

        genre_context = self._genre_blurb(context.detected_genre, rules)

        return DirectionResponse(
            headline=headline,
            detailed_direction=detailed,
            key_decisions=key_decisions,
            musical_targets=targets,
            example_phrase=example_phrase,
            genre_context=genre_context,
            mode=MODE_NEW,
        )

    def _direction_variation(self, context, rules, analysis, targets,
                               length_bars, chord_progression) -> DirectionResponse:
        source_contour = analysis.contour_shape
        start_name = targets["starting_note_name"]
        primary_contour = targets["primary_contour"]
        note_count = analysis.note_count
        pitch_lo, pitch_hi = analysis.pitch_range

        # Build "what to keep / what to change" framing
        keep_clauses = [
            f"the rhythm — your existing pattern of {note_count} notes "
            f"is doing real work; reuse it",
            f"the register — stay near MIDI {pitch_lo}–{pitch_hi} "
            f"({self._midi_to_octave_name(pitch_lo)}–{self._midi_to_octave_name(pitch_hi)})",
            f"the contour family ({source_contour.replace('_', ' ')}) "
            f"so the new version still feels like its sibling",
        ]
        change_clauses = [
            "swap the order of pitches inside the same note pool — "
            "different sequence, same musical vocabulary",
            f"flip the resolution direction: if your source ends going down, "
            f"have the new version land going up (and vice versa)",
            f"if you want stronger contrast, start on the "
            f"{_SCALE_DEGREE_NAMES[targets['starting_degree']]} ({start_name}) "
            f"instead of wherever the source starts",
        ]

        headline = (
            f"Write a variation that keeps the rhythm + register, reorders "
            f"the pitches, and inverts the resolution direction"
        )

        detailed = (
            f"Your source is a {note_count}-note phrase with a "
            f"{source_contour.replace('_', ' ')} contour. The variation should "
            f"feel like a sibling, not a clone. Keep the rhythm exactly — the "
            f"groove already works. Use most of the same pitches, but reorder "
            f"them so the new shape isn't recognizable as the source. The single "
            f"most useful trick: if the source resolves downward at the cadence, "
            f"have the variation resolve upward — that one change makes a "
            f"borrowed phrase feel newly written. Stay inside the source's "
            f"register so it still belongs in the same arrangement slot."
        )

        key_decisions = [
            "Decide: reorder the same notes, or substitute 1-2 with neighboring "
            "scale tones?",
            f"Decide the resolution direction. Source ended "
            f"{self._infer_resolution_direction(analysis)} — invert that for "
            f"the variation.",
            f"Decide the starting note. Either match the source (most "
            f"conservative) or shift to the {_SCALE_DEGREE_NAMES[targets['starting_degree']]} "
            f"({start_name}) for a bit more distance.",
            "Bars 7-8 (if 8-bar) get a small change — octave displacement on the "
            "last note or a swapped tail interval.",
        ]

        example_phrase = self._sketch_example_phrase(
            start_name=start_name,
            primary_contour=source_contour,    # respect the source's contour family
            length_bars=length_bars,
            density=rules["rhythmic_density"],
        )

        genre_context = self._genre_blurb(context.detected_genre, rules)
        genre_context += (
            f" In this style, a tight variation usually keeps register + "
            f"density and changes order + resolution — the audience hears it "
            f"as 'I know this feel' before realizing it's new."
        )

        return DirectionResponse(
            headline=headline,
            detailed_direction=(
                detailed + "\n\nKeep:\n  - " + "\n  - ".join(keep_clauses) +
                "\n\nChange:\n  - " + "\n  - ".join(change_clauses)
            ),
            key_decisions=key_decisions,
            musical_targets=targets,
            example_phrase=example_phrase,
            genre_context=genre_context,
            mode=MODE_VARIATION,
        )

    def _direction_reimagine(self, context, rules, analysis, targets,
                              length_bars, chord_progression) -> DirectionResponse:
        source_contour = analysis.contour_shape
        primary_contour = targets["primary_contour"]
        start_name = targets["starting_note_name"]
        density = rules["rhythmic_density"]

        headline = (
            f"Take the source's feel but write fresh material — different "
            f"rhythm, different shape, same key + section role"
        )

        detailed = (
            f"Reimagine keeps the source as a reference, not a template. "
            f"You'll write a new {length_bars}-bar phrase that does the same "
            f"musical job (the {context.section or 'this section'} of a "
            f"{context.detected_genre} track in {targets['key']}) but with "
            f"different material. The source's contour was "
            f"{source_contour.replace('_', ' ')} — try the genre-canonical "
            f"{primary_contour.replace('_', ' ')} instead. Start on the "
            f"{_SCALE_DEGREE_NAMES[targets['starting_degree']]} ({start_name}) "
            f"for clear identity. Match the source's pitch register so the "
            f"new version slots into the arrangement, but rewrite the rhythm "
            f"and the shape."
        )

        key_decisions = [
            f"Change the contour from {source_contour.replace('_', ' ')} to "
            f"{primary_contour.replace('_', ' ')} (the canonical "
            f"{context.detected_genre} shape).",
            f"Start on the {_SCALE_DEGREE_NAMES[targets['starting_degree']]} "
            f"({start_name}) for a clean reset.",
            f"Rewrite the rhythm — the source's pattern doesn't have to come "
            f"with you. Target {density} density.",
            "Keep the register inside the source's pitch range so the "
            "instruments stay balanced.",
            "Treat the source as 'what role this lead plays', not 'what notes "
            "it uses'.",
        ]

        example_phrase = self._sketch_example_phrase(
            start_name=start_name,
            primary_contour=primary_contour,
            length_bars=length_bars,
            density=density,
        )

        genre_context = self._genre_blurb(context.detected_genre, rules)
        genre_context += (
            f" Reimagine is the right mode when the source 'feels stuck' — "
            f"you need new material but with the same role and key."
        )

        return DirectionResponse(
            headline=headline,
            detailed_direction=detailed,
            key_decisions=key_decisions,
            musical_targets=targets,
            example_phrase=example_phrase,
            genre_context=genre_context,
            mode=MODE_REIMAGINE,
        )

    # ── Sketch + genre blurbs ───────────────────────────────────────────

    def _sketch_example_phrase(self, *, start_name: str,
                                 primary_contour: str,
                                 length_bars: int,
                                 density: str) -> str:
        """Textual sketch — a few bars of pitch-letter movement showing the
        contour. Producers can read this as direction, not literal MIDI."""
        # Contour-driven pitch shape using scale-step abstractions.
        shapes_by_contour = {
            "arch":                       [0, 2, 4, 5, 4, 2, 0, -1],
            "ascending":                  [0, 1, 2, 3, 4, 5, 6, 7],
            "descending":                 [4, 3, 2, 1, 0, -1, -2, -3],
            "ascending_with_resolution":  [0, 2, 4, 5, 4, 3, 2, 0],
            "descending_with_anticipation": [4, 3, 2, 1, 0, -1, 0, 1],
            "plateau":                    [0, 1, 0, -1, 0, 1, 0, -1],
            "valley":                     [3, 2, 0, -1, 0, 2, 3, 4],
            "zigzag":                     [0, 3, 1, 4, 2, 5, 3, 0],
            "wave":                       [0, 3, 4, 2, 0, 3, 4, 2],
            "leap_based":                 [0, 4, 0, 5, 2, 6, 1, 0],
        }
        sketch = shapes_by_contour.get(primary_contour, shapes_by_contour["arch"])
        return (
            f"Sketch ({primary_contour.replace('_', ' ')}): "
            f"opening '{start_name}', then move {sketch[:6]} as scale-step "
            f"offsets relative to '{start_name}'. "
            f"Density: {density}. This is shape direction, not literal pitches — "
            f"choose specific notes from your key that match the contour."
        )

    @staticmethod
    def _midi_to_octave_name(midi: int) -> str:
        names = ["C", "C#", "D", "Eb", "E", "F",
                  "F#", "G", "Ab", "A", "Bb", "B"]
        return f"{names[midi % 12]}{midi // 12 - 1}"

    @staticmethod
    def _infer_resolution_direction(analysis: MelodyAnalysis) -> str:
        """Look at the last few pitches of source to call asc/desc/flat."""
        traj = list(analysis.pitch_trajectory)
        if len(traj) < 2:
            return "flat (too short to tell)"
        tail = traj[-3:]
        net = tail[-1] - tail[0]
        if net >= 2:
            return "ascending"
        if net <= -2:
            return "descending"
        return "flat"

    @staticmethod
    def _genre_blurb(genre: str, rules: dict) -> str:
        contour = max(rules["preferred_contours"], key=rules["preferred_contours"].get)
        density = rules["rhythmic_density"]
        contour_human = contour.replace('_', ' ')
        return (
            f"{genre.replace('_', ' ')} typically uses {_article(contour_human)} "
            f"{contour_human} contour with {density} density. "
            f"That's the canonical shape — deviation is fine, but the "
            f"canonical version is what the audience expects to land."
        )
