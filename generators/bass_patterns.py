"""Bass rhythmic pattern library — Phase 2A.1.3.

Each pattern is a sequence of rhythmic events spanning N bars. The
BassGenerator consumes these by tiling them across a root_progression
(per-bar bass note sequence), transposing per bar to the bar's root.

A pattern's events are stored as
  (beat_offset, duration_beats, velocity_class)
where:
  - beat_offset:    floats in quarter-note beats (so 0.5 = an 8th, 0.25 = a 16th)
                    relative to the start of the pattern
  - duration_beats: how long the note sounds
  - velocity_class: "downbeat" | "offbeat" | "ghost" | "peak" — the generator's
                    velocity_dynamics rules map this to a 0–127 MIDI value

All patterns shipped here are 1 bar long unless explicitly noted. The
generator loops a 1-bar pattern across the full 4-bar window. Multi-bar
patterns (sustained_4bar) are played once and span the whole window.

Per ADR-014, bass character comes from the rhythmic skeleton — different
roots through the SAME pattern feel like the same bassline.
"""

from __future__ import annotations

from dataclasses import dataclass, field


# ── Velocity class constants ─────────────────────────────────────────────────
# String tags used inside templates. The generator's velocity_dynamics
# (from GENRE_BASS_RULES) maps these to actual 0-127 MIDI values per genre.
VEL_DOWNBEAT = "downbeat"
VEL_OFFBEAT  = "offbeat"
VEL_GHOST    = "ghost"
VEL_PEAK     = "peak"


@dataclass
class BassPattern:
    name:         str
    bars:         int                                   # how many bars the pattern spans
    events:       list[tuple[float, float, str]]        # (beat_offset, duration_beats, velocity_class)
    description:  str = ""
    octave_jumps: list[int] = field(default_factory=list)   # event indices to push up one octave

    @property
    def total_beats(self) -> int:
        return self.bars * 4


# ── Patterns ─────────────────────────────────────────────────────────────────
# Beat positions reference quarter-note beats. 0.0 = downbeat of bar,
# 0.5 = "&" of beat 1 (the 8th-note offbeat), 0.25 = "e" of beat 1 (16th).

# Offbeat 8ths — the "umpa-umpa" bass that defines tech-house and the
# 8th-note variant of progressive-trance bass. Hits on the "&" of every beat.
OFFBEAT_8THS = BassPattern(
    name="offbeat_8ths",
    bars=1,
    events=[
        (0.5, 0.25, VEL_OFFBEAT),
        (1.5, 0.25, VEL_OFFBEAT),
        (2.5, 0.25, VEL_OFFBEAT),
        (3.5, 0.25, VEL_OFFBEAT),
    ],
    description="The classic 8th-note offbeat — hits on every '&' of the bar",
)

# Offbeat 16ths — denser progressive-trance/melodic-techno feel. Hits on
# every offbeat 16th: the "e" and "a" of every beat.
OFFBEAT_16THS = BassPattern(
    name="offbeat_16ths",
    bars=1,
    events=[
        (0.25, 0.125, VEL_OFFBEAT),
        (0.5,  0.125, VEL_OFFBEAT),
        (0.75, 0.125, VEL_OFFBEAT),
        (1.25, 0.125, VEL_OFFBEAT),
        (1.5,  0.125, VEL_OFFBEAT),
        (1.75, 0.125, VEL_OFFBEAT),
        (2.25, 0.125, VEL_OFFBEAT),
        (2.5,  0.125, VEL_OFFBEAT),
        (2.75, 0.125, VEL_OFFBEAT),
        (3.25, 0.125, VEL_OFFBEAT),
        (3.5,  0.125, VEL_OFFBEAT),
        (3.75, 0.125, VEL_OFFBEAT),
    ],
    description="Dense 16th offbeats — fills the gaps between kicks",
)

# Rolling 16ths — constant 16th note drive. Peak-time techno + bigger drops.
ROLLING_16THS = BassPattern(
    name="rolling_16ths",
    bars=1,
    events=[
        (i * 0.25, 0.25, VEL_DOWNBEAT if i % 4 == 0 else VEL_OFFBEAT)
        for i in range(16)
    ],
    description="Constant 16th note drive — relentless, peak-time feel",
)

# Syncopated offbeat — offbeat 8ths with extra ghost hits on the "e" or "a"
# of beats 2 and 4. Adds groove without filling the bar.
SYNCOPATED_OFFBEAT = BassPattern(
    name="syncopated_offbeat",
    bars=1,
    events=[
        (0.5,  0.25, VEL_OFFBEAT),
        (1.25, 0.125, VEL_GHOST),
        (1.5,  0.25, VEL_OFFBEAT),
        (2.5,  0.25, VEL_OFFBEAT),
        (3.25, 0.125, VEL_GHOST),
        (3.5,  0.25, VEL_OFFBEAT),
        (3.75, 0.125, VEL_GHOST),
    ],
    description="Offbeats + 16th-note ghost hits for groove",
)

# Walking 8ths — quarter-bracketed 8th-note walk. Synthwave / future-bass.
WALKING_8THS = BassPattern(
    name="walking_8ths",
    bars=1,
    events=[
        (0.0, 0.5, VEL_DOWNBEAT),
        (0.5, 0.5, VEL_OFFBEAT),
        (1.0, 0.5, VEL_DOWNBEAT),
        (1.5, 0.5, VEL_OFFBEAT),
        (2.0, 0.5, VEL_DOWNBEAT),
        (2.5, 0.5, VEL_OFFBEAT),
        (3.0, 0.5, VEL_DOWNBEAT),
        (3.5, 0.5, VEL_OFFBEAT),
    ],
    description="Walking 8th notes — every 8th sounds, alternating accents",
)

# Sustained 4-bar — one note held the entire 4-bar window. Future-bass /
# big-room. The generator emits this once across 4 bars (no retriggering).
SUSTAINED_4BAR = BassPattern(
    name="sustained_4bar",
    bars=4,
    events=[
        (0.0, 16.0, VEL_PEAK),
    ],
    description="One sustained note across 4 bars — sub-bass drone",
)

# Sidechain sustained — held but retriggered each bar to simulate sidechain
# pump (the actual sidechain compression is producer-side; we just retrigger
# so each bar has a fresh velocity peak).
SIDECHAIN_SUSTAINED = BassPattern(
    name="sidechain_sustained",
    bars=1,
    events=[
        (0.0, 4.0, VEL_PEAK),
    ],
    description="Sustained bar-long note — retriggers every bar for sidechain pump",
)

# Swing quarters — lazy quarter-note bass with a swung feel (we emit the
# straight quarters; the swing comes from the MIDI device or DAW groove).
SWING_QUARTERS = BassPattern(
    name="swing_quarters",
    bars=1,
    events=[
        (0.0, 0.5, VEL_DOWNBEAT),
        (1.0, 0.5, VEL_OFFBEAT),
        (2.0, 0.5, VEL_DOWNBEAT),
        (3.0, 0.5, VEL_OFFBEAT),
    ],
    description="Lazy quarter notes — lo-fi / chill feel",
)

# Dotted 1/8 — eighth + sixteenth pattern common in deep house. Each beat
# fires as "dotted 8th + 16th" giving an asymmetric push.
DOTTED_18 = BassPattern(
    name="dotted_18",
    bars=1,
    events=[
        (0.0,  0.375, VEL_DOWNBEAT),
        (0.75, 0.25,  VEL_OFFBEAT),
        (1.0,  0.375, VEL_DOWNBEAT),
        (1.75, 0.25,  VEL_OFFBEAT),
        (2.0,  0.375, VEL_DOWNBEAT),
        (2.75, 0.25,  VEL_OFFBEAT),
        (3.0,  0.375, VEL_DOWNBEAT),
        (3.75, 0.25,  VEL_OFFBEAT),
    ],
    description="Dotted 8th + 16th — deep house asymmetric push",
)

# Walking bassline — quarter-note walk with passing tones (offbeat 8ths
# act as chromatic approach to the next bar). Disco / nu-disco.
WALKING_BASSLINE = BassPattern(
    name="walking_bassline",
    bars=1,
    events=[
        (0.0, 0.4, VEL_DOWNBEAT),
        (1.0, 0.4, VEL_OFFBEAT),
        (2.0, 0.4, VEL_DOWNBEAT),
        (3.0, 0.4, VEL_OFFBEAT),
        (3.5, 0.5, VEL_GHOST),   # approach tone leading into next bar
    ],
    description="Quarter-note walk with chromatic approach — disco style",
)

# Downbeat quarters — bass on every quarter, the most generic pattern.
DOWNBEAT_QUARTERS = BassPattern(
    name="downbeat_quarters",
    bars=1,
    events=[
        (0.0, 0.9, VEL_DOWNBEAT),
        (1.0, 0.9, VEL_DOWNBEAT),
        (2.0, 0.9, VEL_DOWNBEAT),
        (3.0, 0.9, VEL_DOWNBEAT),
    ],
    description="Bass on every quarter — simple downbeat pattern",
)

# Variation pattern: offbeat 8ths + 16th-note flourishes on beats 2/4
OFFBEAT_8THS_FLOURISH = BassPattern(
    name="offbeat_8ths_flourish",
    bars=1,
    events=[
        (0.5,  0.25, VEL_OFFBEAT),
        (1.25, 0.125, VEL_GHOST),
        (1.5,  0.125, VEL_OFFBEAT),
        (1.75, 0.125, VEL_GHOST),
        (2.5,  0.25, VEL_OFFBEAT),
        (3.25, 0.125, VEL_GHOST),
        (3.5,  0.125, VEL_OFFBEAT),
        (3.75, 0.125, VEL_GHOST),
    ],
    description="Offbeat 8ths with 16th flourishes — tech-house variation",
)

# Variation pattern: rolling 16ths with periodic octave jumps
ROLLING_16THS_OCTAVE = BassPattern(
    name="rolling_16ths_octave",
    bars=2,                       # 2-bar pattern — octave jumps in bar 2
    events=[
        (i * 0.25, 0.25, VEL_DOWNBEAT if i % 4 == 0 else VEL_OFFBEAT)
        for i in range(16)
    ] + [
        (4.0 + i * 0.25, 0.25, VEL_DOWNBEAT if i % 4 == 0 else VEL_OFFBEAT)
        for i in range(16)
    ],
    description="Rolling 16ths — 2-bar pattern, second bar one octave up",
    octave_jumps=list(range(16, 32)),   # bar 2 events all jump up one octave
)


# ── Library ─────────────────────────────────────────────────────────────────

PATTERN_LIBRARY: dict[str, BassPattern] = {
    p.name: p for p in (
        OFFBEAT_8THS,
        OFFBEAT_16THS,
        ROLLING_16THS,
        SYNCOPATED_OFFBEAT,
        WALKING_8THS,
        SUSTAINED_4BAR,
        SIDECHAIN_SUSTAINED,
        SWING_QUARTERS,
        DOTTED_18,
        WALKING_BASSLINE,
        DOWNBEAT_QUARTERS,
        OFFBEAT_8THS_FLOURISH,
        ROLLING_16THS_OCTAVE,
    )
}


def get_pattern(name: str) -> BassPattern:
    """Look up a pattern by name. Raises KeyError when missing — callers
    should validate genre rules at module-import time, not at runtime."""
    if name not in PATTERN_LIBRARY:
        raise KeyError(
            f"unknown bass pattern {name!r}. Known: {sorted(PATTERN_LIBRARY)}"
        )
    return PATTERN_LIBRARY[name]
