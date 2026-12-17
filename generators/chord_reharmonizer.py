"""ChordReharmonizer — Phase 2A.1.2 — first concrete TRAX generator.

Takes a target chord (e.g. "Cmin9") plus genre context and produces three
MIDI variations of that chord using voicings grounded in the genre's
harmonic patterns.

Variations:
  v1 — tight voicing    (all chord tones within one octave)
  v2 — spread voicing   (bass an octave below, voices stacked)
  v3 — extended voicing (spread + 9th/11th/13th color tones)

Each variation is rendered with a genre-appropriate rhythmic pattern
(sustained, stab, etc) and written as a Standard MIDI File.
"""

from __future__ import annotations

import logging
import tempfile
from pathlib import Path
from typing import Optional

from generators.base                 import BaseGenerator
from generators.chord_parser         import (
    ChordParseError, ChordSpec, parse_chord,
)
from generators.generation_context   import GenerationContext
from generators.genre_voicing_rules  import apply_genre_rules, get_genre_voicing_rules
from generators.output_modes         import OutputMode
from generators.output_writers       import NoteEvent, TICKS_PER_BEAT
from generators.rhythmic_patterns    import RhythmicEvent, genre_rhythm_for_chord
from generators.voicing_strategies   import (
    extended_voicing, spread_voicing, tight_voicing,
)


logger = logging.getLogger(__name__)


# Variation labels for filenames and reporting
_VARIATION_STRATEGIES = [
    ("tight",    tight_voicing),
    ("spread",   spread_voicing),
    ("extended", extended_voicing),
]


class ChordReharmonizer(BaseGenerator):
    """Produces 3 MIDI variations of a target chord in a genre-aware style."""

    generator_name = "chord_reharmonizer"

    def generate(self, context: GenerationContext, *,
                 target_chord: str,
                 output_dir: Optional[Path] = None,
                 ) -> dict[OutputMode, list[Path]]:
        """Generate chord variations for `target_chord` and return the
        written file paths grouped by OutputMode.

        Args:
          context:      GenerationContext (user_key, user_bpm, genre, section)
          target_chord: chord notation (e.g. "Cmin9", "Bbmaj7", "Fsus4")
          output_dir:   directory to write outputs into. If None, a tempdir
                        is created under /tmp.

        Raises:
          ChordParseError — when target_chord can't be parsed.
        """
        spec = parse_chord(target_chord)
        logger.debug("Parsed %r → %r", target_chord, spec)

        if output_dir is None:
            output_dir = Path(tempfile.mkdtemp(prefix="trax_chord_reharm_"))
        else:
            output_dir = Path(output_dir)
            output_dir.mkdir(parents=True, exist_ok=True)

        # ── Choose the genre to look up rules + rhythm against ──
        # Fall back to a compatible genre when the primary is low_sample, so
        # the rules + rhythm come from a better-supported neighbor. The
        # context still carries the original genre — filenames use that.
        rules_genre = context.detected_genre
        if self.kb.is_low_sample(rules_genre):
            fallback = self.kb.get_fallback_genre(rules_genre)
            if fallback:
                logger.info(
                    "Genre %r is low_sample — using rules from %r",
                    rules_genre, fallback,
                )
                rules_genre = fallback

        rules    = get_genre_voicing_rules(rules_genre)
        rhythm   = genre_rhythm_for_chord(rules_genre, context.user_bpm, ts_num=4)

        # Honor context.variation_count up to len(_VARIATION_STRATEGIES) — the
        # three strategies are the meaningful axes; extra requests get the
        # same three back (frontend can choose to display fewer).
        n_variations = min(context.variation_count, len(_VARIATION_STRATEGIES))

        results: dict[OutputMode, list[Path]] = {m: [] for m in context.output_modes}

        for idx in range(n_variations):
            _label, strategy = _VARIATION_STRATEGIES[idx]
            raw_pitches  = strategy(spec)
            final_pitches = apply_genre_rules(raw_pitches, rules)
            notes        = _build_note_events(final_pitches, rhythm)

            written = self._write_outputs(
                notes, context, variation_idx=idx,
                output_dir=output_dir,
            )
            for mode, path in written.items():
                results[mode].append(path)

        return results

    # ── Debug / introspection helpers ──────────────────────────────────

    def describe_voicings(self, target_chord: str, *,
                           genre: Optional[str] = None,
                           ) -> dict:
        """Return the three variations' pitch lists without writing any
        files. Useful for the smoke test + future UI previews."""
        spec = parse_chord(target_chord)
        rules_genre = genre or "progressive_trance"
        if self.kb.is_low_sample(rules_genre):
            fb = self.kb.get_fallback_genre(rules_genre)
            if fb:
                rules_genre = fb
        rules = get_genre_voicing_rules(rules_genre)

        out: dict[str, list[int]] = {}
        for label, strategy in _VARIATION_STRATEGIES:
            raw = strategy(spec)
            out[label] = apply_genre_rules(raw, rules)
        return {
            "chord":       repr(spec),
            "rules_genre": rules_genre,
            "voicings":    out,
        }


# ── Helpers ─────────────────────────────────────────────────────────────────

def _build_note_events(pitches: list[int],
                        rhythm: list[RhythmicEvent],
                        ) -> list[NoteEvent]:
    """Cross-product the pitch list with the rhythmic event list — every
    pitch sounds on every rhythmic hit."""
    events: list[NoteEvent] = []
    for r in rhythm:
        start_tick    = int(round(r.beat_offset    * TICKS_PER_BEAT))
        duration_ticks = max(1, int(round(r.duration_beats * TICKS_PER_BEAT)))
        for p in pitches:
            events.append(NoteEvent(
                pitch=p,
                start_tick=start_tick,
                duration_ticks=duration_ticks,
                velocity=r.velocity,
            ))
    return events
