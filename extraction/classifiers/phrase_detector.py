"""Phrase boundary detection inside a monophonic / sparsely-polyphonic line.

Heuristic v1 per Step 3 brief: detect by gaps (>1 bar of rest) and by section
boundaries. Repetition-based detection is deliberately omitted from v1 — it
adds complexity and the gap-based split already produces musically sensible
phrases on the trance / EDM material we'll review at Step 4.

Returns a list of Phrase records, each with:
  - phrase_idx
  - section (label, populated by caller from structural_template)
  - start_beats / end_beats
  - notes: list[NoteEvent] subset within the phrase
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Phrase:
    phrase_idx:  int
    section:     str | None
    start_beats: float
    end_beats:   float
    notes:       list


def detect_phrases(
    notes: list,
    *,
    beats_per_bar: int,
    gap_threshold_bars: float = 1.0,
    section_boundaries: list[tuple[float, float, str]] | None = None,
) -> list[Phrase]:
    """Split a sequence of NoteEvent into phrases.

    `notes` must have `.start_beats` and `.duration_beats` attributes — accepts
    als_parser.NoteEvent directly.

    A new phrase starts when:
      (a) the gap between previous-note-end and next-note-start exceeds
          `gap_threshold_bars` × `beats_per_bar`, OR
      (b) the next note crosses a section boundary in `section_boundaries`.

    `section_boundaries` is a list of (start_beats, end_beats, label) tuples
    (e.g. derived from structural_template.sections_json).
    """
    if not notes:
        return []

    notes_sorted = sorted(notes, key=lambda n: n.start_beats)

    gap_threshold_beats = gap_threshold_bars * max(beats_per_bar, 1)

    def section_at(t: float) -> str | None:
        if not section_boundaries:
            return None
        for s, e, lbl in section_boundaries:
            if s <= t < e:
                return lbl
        return None

    phrases: list[Phrase] = []
    cur_notes: list = [notes_sorted[0]]
    cur_section = section_at(notes_sorted[0].start_beats)

    for prev, cur in zip(notes_sorted, notes_sorted[1:]):
        prev_end = prev.start_beats + prev.duration_beats
        gap = cur.start_beats - prev_end
        cur_sec = section_at(cur.start_beats)

        section_changed = (cur_section is not None and cur_sec is not None
                           and cur_sec != cur_section)

        if gap > gap_threshold_beats or section_changed:
            # close the current phrase, open a new one
            phrases.append(Phrase(
                phrase_idx  = len(phrases),
                section     = cur_section,
                start_beats = cur_notes[0].start_beats,
                end_beats   = cur_notes[-1].start_beats + cur_notes[-1].duration_beats,
                notes       = cur_notes,
            ))
            cur_notes = []
            cur_section = cur_sec
        cur_notes.append(cur)

    if cur_notes:
        phrases.append(Phrase(
            phrase_idx  = len(phrases),
            section     = cur_section,
            start_beats = cur_notes[0].start_beats,
            end_beats   = cur_notes[-1].start_beats + cur_notes[-1].duration_beats,
            notes       = cur_notes,
        ))

    return phrases
