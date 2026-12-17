"""Reusable pattern classifiers for the Phase 2 extractors.

These modules contain the simple heuristic v1 implementations agreed at the
Step 3 brief. They are deliberately lightweight — tunable from Step 4 review
output rather than over-engineered upfront.

Each classifier is pure (no I/O, no DB writes). The extractors compose them
with parser output to produce DB rows.
"""

__all__ = [
    "roman_numeral",
    "drum_pattern",
    "phrase_detector",
    "contour_shape",
    "voice_leading",
]
