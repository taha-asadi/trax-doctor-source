"""Drum hit-pattern classifier (4-on-the-floor / backbeat / syncopated / breakbeat / sparse).

Heuristic v1 per Step 3 brief: count hits per beat position over one bar,
match against templates. Bins onsets to 16th-note grid positions (0..15)
and labels the resulting hit-occupancy pattern.

`pattern_hash` returned here is the human-readable label, NOT a cryptographic
hash. The aggregator may build a real hash later if we want template
clustering across files; for now the label is the queryable signature.
"""

from __future__ import annotations

from typing import Iterable


_GRID_BINS_PER_BAR = 16          # 16th-note grid
_KICK_PITCHES   = {35, 36}        # GM acoustic bass drum + bass drum 1
_SNARE_PITCHES  = {37, 38, 39, 40}  # side stick + acoustic snare + electric + hand clap (clap close enough)
_HAT_PITCHES_CL = {42, 44}        # closed hi-hat + pedal
_HAT_PITCHES_OP = {46}            # open hi-hat
_RIDE_PITCHES   = {51, 53, 59}    # ride cymbal 1 + bell + ride 2


def quantize_to_bar_grid(
    onset_times_beats: Iterable[float],
    beats_per_bar: int,
) -> list[int]:
    """Return a list of grid-bin occupancies (length 16). Each bin is the
    count of onsets that fell in that bin across whatever bars the source
    spans — densities accumulate across repetitions, which is fine for
    pattern classification since we normalize to occupancy."""
    bins = [0] * _GRID_BINS_PER_BAR
    if beats_per_bar <= 0:
        return bins
    bar_length_beats = float(beats_per_bar)
    bin_width = bar_length_beats / _GRID_BINS_PER_BAR
    for t in onset_times_beats:
        # Position within bar
        in_bar = t % bar_length_beats
        idx = int(round(in_bar / bin_width)) % _GRID_BINS_PER_BAR
        bins[idx] += 1
    return bins


def classify_drum_pattern(bins: list[int]) -> str:
    """Label a 16-bin occupancy list."""
    if not bins or sum(bins) == 0:
        return "silence"

    total = sum(bins)
    # Quarter-note positions: bins 0, 4, 8, 12
    quarter_idx     = {0, 4, 8, 12}
    backbeat_idx    = {4, 12}             # 2 and 4 in 4/4
    eighth_off_idx  = {2, 6, 10, 14}      # &-of-1, &-of-2, &-of-3, &-of-4
    sixteenth_idx   = {1, 3, 5, 7, 9, 11, 13, 15}

    quarter_hits   = sum(bins[i] for i in quarter_idx)
    backbeat_hits  = sum(bins[i] for i in backbeat_idx)
    eighth_off_hit = sum(bins[i] for i in eighth_off_idx)
    sixteenth_hits = sum(bins[i] for i in sixteenth_idx)

    quarter_frac  = quarter_hits  / total
    backbeat_frac = backbeat_hits / total
    off_frac      = eighth_off_hit / total
    sx_frac       = sixteenth_hits / total

    # 4-on-the-floor: hits on all 4 quarter positions, majority of onsets
    # land there
    quarter_occupancy = sum(1 for i in quarter_idx if bins[i] > 0)
    if quarter_occupancy == 4 and quarter_frac >= 0.6:
        return "4_on_floor"

    # Backbeat: hits ONLY on 2 and 4 (typical of standalone snares)
    backbeat_occupancy = sum(1 for i in backbeat_idx if bins[i] > 0)
    if backbeat_occupancy == 2 and backbeat_frac >= 0.6 and quarter_frac - backbeat_frac < 0.15:
        return "backbeat"

    # Breakbeat: kick on 1 + irregular snare placements + heavy 16ths
    if bins[0] > 0 and sx_frac >= 0.35 and quarter_frac < 0.5:
        return "breakbeat"

    # Syncopated: more off-beats than on-beats
    if off_frac > quarter_frac:
        return "syncopated"

    # Sparse: fewer than 4 distinct positions occupied
    distinct_positions = sum(1 for b in bins if b > 0)
    if distinct_positions <= 3:
        return "sparse"

    return "irregular"


def classify_element_pattern(
    pitches: Iterable[int],
    onset_times_beats: Iterable[float],
    beats_per_bar: int,
    element_filter: set[int] | None = None,
) -> str:
    """End-to-end: filter notes by element pitch set (e.g. kick = {35,36}),
    quantize to bar grid, classify. Use `element_filter=None` to classify
    all hits regardless of pitch (useful for already-isolated drum tracks).
    """
    if element_filter is None:
        filtered_times = list(onset_times_beats)
    else:
        filtered_times = [
            t for p, t in zip(pitches, onset_times_beats)
            if p in element_filter
        ]
    bins = quantize_to_bar_grid(filtered_times, beats_per_bar)
    return classify_drum_pattern(bins)


# GM drum-map pitch sets exposed for use in midi_extractor + als_extractor.
ELEMENT_PITCH_SETS = {
    "kick":       _KICK_PITCHES,
    "snare":      _SNARE_PITCHES,
    "hat_closed": _HAT_PITCHES_CL,
    "hat_open":   _HAT_PITCHES_OP,
    "ride":       _RIDE_PITCHES,
}
