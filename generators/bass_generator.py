"""BassGenerator — Phase 2A.1.3 — second concrete TRAX generator.

Produces 3 MIDI bass-line variations grounded in genre conventions.
Rhythm-first design per ADR-014: pattern selection drives character;
root_progression carries harmony.

Variations:
  v1 — genre-canonical pattern   (the textbook bass for this genre)
  v2 — alternative pattern       (different style within the genre's vocabulary)
  v3 — variation pattern         (busier, suitable for drop intensity)
"""

from __future__ import annotations

import logging
import tempfile
from pathlib import Path
from typing import Optional

from generators.base                 import BaseGenerator
from generators.bass_patterns        import (
    BassPattern, PATTERN_LIBRARY, get_pattern,
    VEL_DOWNBEAT, VEL_OFFBEAT, VEL_GHOST, VEL_PEAK,
)
from generators.bass_progression     import chord_progression_to_bass_roots
from generators.chord_parser         import PITCH_CLASS
from generators.generation_context   import GenerationContext
from generators.genre_bass_rules     import (
    get_genre_bass_rules, is_single_root_drone,
)
from generators.output_modes         import OutputMode
from generators.output_writers       import NoteEvent, TICKS_PER_BEAT


logger = logging.getLogger(__name__)


_TOTAL_BARS = 4    # all variations span 4 bars of bass
_BEATS_PER_BAR = 4


class BassGenerator(BaseGenerator):
    """Produces 3 MIDI bass line variations from a genre + key + BPM context."""

    generator_name = "bass_generator"

    def generate(self, context: GenerationContext, *,
                 root_progression: Optional[list[str]] = None,
                 style_hint: Optional[str] = None,
                 output_dir: Optional[Path] = None,
                 ) -> dict[OutputMode, list[Path]]:
        """Generate bass variations.

        Args:
          context:          GenerationContext (user_key, user_bpm, genre, section)
          root_progression: list of bass note names per bar (e.g. ["G","G","F","Eb"])
                            If None, derived from genre conventions + KB.
          style_hint:       optional pattern-style override
                            (e.g. "syncopated", "rolling", "offbeat").
                            When provided, forces v1 to a pattern matching the hint.
          output_dir:       where to write .mid files. Tempdir under /tmp if None.
        """
        rules_genre = self._effective_genre(context.detected_genre)
        rules = get_genre_bass_rules(rules_genre)

        # ── Build the per-bar root progression ──
        if root_progression is not None and root_progression:
            roots = list(root_progression)
        else:
            roots = self._derive_root_progression(context, rules_genre)
        # Tile to 4 bars
        roots = (roots * ((_TOTAL_BARS // len(roots)) + 1))[:_TOTAL_BARS] if roots else \
                [self._key_root(context.user_key)] * _TOTAL_BARS

        # ── Pattern selection ──
        v1_pattern_name = self._resolve_pattern_for_style(rules, style_hint, slot="primary")
        v2_pattern_name = self._resolve_pattern_for_style(rules, None,        slot="alternative")
        v3_pattern_name = self._resolve_pattern_for_style(rules, None,        slot="variation")
        pattern_names   = [v1_pattern_name, v2_pattern_name, v3_pattern_name]

        # ── Output dir ──
        if output_dir is None:
            output_dir = Path(tempfile.mkdtemp(prefix="trax_bass_"))
        else:
            output_dir = Path(output_dir)
            output_dir.mkdir(parents=True, exist_ok=True)

        # ── Honor variation_count up to len(strategies) ──
        n_variations = min(context.variation_count, len(pattern_names))
        results: dict[OutputMode, list[Path]] = {m: [] for m in context.output_modes}

        for idx in range(n_variations):
            pattern = get_pattern(pattern_names[idx])
            notes   = self._render_pattern(pattern, roots, rules)
            written = self._write_outputs(
                notes, context, variation_idx=idx,
                output_dir=output_dir,
            )
            for mode, path in written.items():
                results[mode].append(path)

        return results

    # ── Inspection helper ──────────────────────────────────────────────

    def describe_variations(self, context: GenerationContext, *,
                              root_progression: Optional[list[str]] = None,
                              style_hint: Optional[str] = None,
                              ) -> dict:
        """Return pattern selection + roots + pitch sequences without writing
        any files. Used by the smoke test + future UI previews."""
        rules_genre = self._effective_genre(context.detected_genre)
        rules = get_genre_bass_rules(rules_genre)
        roots = root_progression or self._derive_root_progression(context, rules_genre)
        roots = (roots * ((_TOTAL_BARS // len(roots)) + 1))[:_TOTAL_BARS] if roots else \
                [self._key_root(context.user_key)] * _TOTAL_BARS

        out: dict = {
            "rules_genre":       rules_genre,
            "root_progression":  roots,
            "octave_range":      rules["octave_range"],
            "variations":        {},
        }
        for slot, label in (("primary", "v1"), ("alternative", "v2"), ("variation", "v3")):
            pattern_name = self._resolve_pattern_for_style(
                rules, style_hint if slot == "primary" else None, slot=slot,
            )
            pattern = get_pattern(pattern_name)
            notes   = self._render_pattern(pattern, roots, rules)
            out["variations"][label] = {
                "pattern":  pattern_name,
                "n_notes":  len(notes),
                "pitches":  sorted({n.pitch for n in notes}),
            }
        return out

    # ── Internals ──────────────────────────────────────────────────────

    def _effective_genre(self, genre: str) -> str:
        """Fall back to a compatible genre when primary is low_sample."""
        if self.kb.is_low_sample(genre):
            fb = self.kb.get_fallback_genre(genre)
            if fb:
                logger.info("Genre %r is low_sample — using rules from %r", genre, fb)
                return fb
        return genre

    def _derive_root_progression(self, context: GenerationContext,
                                   rules_genre: str) -> list[str]:
        """When the caller didn't supply root_progression, generate one
        based on genre conventions + knowledge base."""
        # Drone-style genres sit on the key root
        if is_single_root_drone(rules_genre):
            return [self._key_root(context.user_key)] * _TOTAL_BARS

        # Multi-chord genres pull the top progression from the KB
        progressions = self.kb.get_common_progressions(
            rules_genre, section=context.section, min_frequency=0.05,
        )
        if not progressions:
            return [self._key_root(context.user_key)] * _TOTAL_BARS
        top = progressions[0]["pattern"]
        roots = chord_progression_to_bass_roots(top, context.user_key)
        return roots or [self._key_root(context.user_key)] * _TOTAL_BARS

    @staticmethod
    def _key_root(key_str: str) -> str:
        """Pull just the letter (with accidental) from a key string like
        'G minor' or 'Bb major'."""
        s = (key_str or "").strip().split()[0]
        return s

    @staticmethod
    def _resolve_pattern_for_style(rules: dict, style_hint: Optional[str],
                                     *, slot: str) -> str:
        """Choose a pattern name. When `style_hint` is set, scan the pattern
        library for a name containing the hint and use that. Otherwise pick
        the rule's named pattern for the given slot."""
        if style_hint:
            hint = style_hint.lower().strip()
            # First try exact match in library
            if hint in PATTERN_LIBRARY:
                return hint
            # Then substring match
            for name in PATTERN_LIBRARY:
                if hint in name:
                    return name
            logger.warning("Style hint %r not found in library — falling back to rule slot %r",
                           style_hint, slot)
        slot_key = f"{slot}_pattern"
        return rules.get(slot_key) or get_genre_bass_rules("__missing__")[slot_key]

    @staticmethod
    def _resolve_velocity(velocity_class: str, dynamics: dict) -> int:
        """Map a velocity class tag ('downbeat'/'offbeat'/'ghost'/'peak') to
        an integer MIDI velocity. Defaults backstop missing keys."""
        defaults = {VEL_DOWNBEAT: 100, VEL_OFFBEAT: 90, VEL_GHOST: 65, VEL_PEAK: 115}
        return dynamics.get(velocity_class, defaults.get(velocity_class, 100))

    @staticmethod
    def _note_for_root(note_name: str, octave_range: tuple[int, int]) -> int:
        """Pick a MIDI pitch for the given note name (e.g. 'G', 'Eb') that
        sits within `octave_range`. Lowest pitch in range wins (subby feel)."""
        pc = PITCH_CLASS.get(note_name)
        if pc is None:
            pc = 0   # default to C if unknown
        low, high = octave_range
        # Find the lowest MIDI pitch with this pc that is >= low
        # MIDI: C-1=0, so pc 0 at MIDI 0, 12, 24, ...
        base = (low // 12) * 12 + pc
        while base < low:
            base += 12
        if base > high:
            # Octave range tighter than expected — clamp without panicking
            base = low + (pc % 12)
        return base

    def _render_pattern(self, pattern: BassPattern, roots: list[str],
                          rules: dict) -> list[NoteEvent]:
        """Tile `pattern` across the 4-bar window, transposing per bar to the
        matching root in `roots`. Returns NoteEvent list ready for write_midi."""
        events: list[NoteEvent] = []
        octave_range = rules["octave_range"]
        dynamics     = rules["velocity_dynamics"]

        # How many times we play the pattern. A 1-bar pattern plays 4 times,
        # a 2-bar pattern plays 2 times, a 4-bar pattern plays once.
        loops = max(1, _TOTAL_BARS // pattern.bars)

        for loop_idx in range(loops):
            loop_bar_offset = loop_idx * pattern.bars

            for evt_idx, (beat_offset, duration_beats, vel_class) in enumerate(pattern.events):
                # Absolute beat in the 4-bar window
                abs_beat   = loop_bar_offset * _BEATS_PER_BAR + beat_offset
                if abs_beat >= _TOTAL_BARS * _BEATS_PER_BAR:
                    continue
                # Which bar does this event live in?
                bar_idx    = int(abs_beat // _BEATS_PER_BAR)
                if bar_idx >= len(roots):
                    bar_idx = len(roots) - 1
                root_note  = roots[bar_idx]
                pitch      = self._note_for_root(root_note, octave_range)
                # Octave jump for pattern-specified events (e.g. bar 2 of rolling_16ths_octave)
                global_evt_idx = loop_idx * len(pattern.events) + evt_idx
                if evt_idx in pattern.octave_jumps:
                    pitch += 12
                    while pitch > octave_range[1] + 12:
                        pitch -= 12

                start_tick    = int(round(abs_beat * TICKS_PER_BEAT))
                duration_ticks = max(1, int(round(duration_beats * TICKS_PER_BEAT)))
                velocity      = self._resolve_velocity(vel_class, dynamics)

                events.append(NoteEvent(
                    pitch=pitch,
                    start_tick=start_tick,
                    duration_ticks=duration_ticks,
                    velocity=velocity,
                ))
        return events
