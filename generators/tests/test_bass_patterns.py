"""Unit tests for generators.bass_patterns."""

from __future__ import annotations

from generators.tests._common   import check, expect_raises, report_and_exit
from generators.bass_patterns   import (
    BassPattern, PATTERN_LIBRARY, get_pattern,
    VEL_DOWNBEAT, VEL_OFFBEAT, VEL_GHOST, VEL_PEAK,
)


_REQUIRED_PATTERNS = {
    "offbeat_8ths", "offbeat_16ths", "rolling_16ths", "syncopated_offbeat",
    "walking_8ths", "sustained_4bar", "sidechain_sustained", "swing_quarters",
    "dotted_18", "walking_bassline", "downbeat_quarters",
}

_VALID_VELOCITY_CLASSES = {VEL_DOWNBEAT, VEL_OFFBEAT, VEL_GHOST, VEL_PEAK}


def main():
    print("=" * 78)
    print("BASS PATTERNS TESTS")
    print("=" * 78)

    # ── All required patterns exist ──
    missing = _REQUIRED_PATTERNS - set(PATTERN_LIBRARY)
    check("All required patterns present in library",
          not missing, f"-> missing: {missing}" if missing else "")
    check("Pattern library has at least 11 patterns",
          len(PATTERN_LIBRARY) >= 11, f"-> {len(PATTERN_LIBRARY)}")

    # ── Each pattern has valid structure ──
    for name, pattern in PATTERN_LIBRARY.items():
        check(f"{name}: is BassPattern instance",
              isinstance(pattern, BassPattern), "")
        check(f"{name}: bars >= 1",
              pattern.bars >= 1, f"-> bars={pattern.bars}")
        check(f"{name}: has events",
              len(pattern.events) >= 1, f"-> {len(pattern.events)} events")
        check(f"{name}: total_beats consistent",
              pattern.total_beats == pattern.bars * 4,
              f"-> {pattern.total_beats}")

        # Each event has valid (beat_offset, duration, velocity_class)
        for i, evt in enumerate(pattern.events):
            check(f"{name}[{i}]: tuple of 3",
                  len(evt) == 3, f"-> {evt}")
            beat_offset, duration, vel_class = evt
            check(f"{name}[{i}]: beat_offset is numeric and in range",
                  isinstance(beat_offset, (int, float)) and 0 <= beat_offset <= pattern.total_beats,
                  f"-> {beat_offset}")
            check(f"{name}[{i}]: duration positive",
                  isinstance(duration, (int, float)) and duration > 0,
                  f"-> {duration}")
            check(f"{name}[{i}]: vel_class is recognized",
                  vel_class in _VALID_VELOCITY_CLASSES,
                  f"-> {vel_class!r}")

    # ── Pattern-specific sanity checks ──

    # offbeat_8ths fires 4 times in a bar, all on the "&"
    p = PATTERN_LIBRARY["offbeat_8ths"]
    check("offbeat_8ths has 4 hits",
          len(p.events) == 4, f"-> {len(p.events)}")
    check("offbeat_8ths all on '&' offbeats",
          all(abs((e[0] - 0.5) % 1.0) < 0.001 for e in p.events),
          f"-> {[e[0] for e in p.events]}")

    # rolling_16ths has 16 hits
    p = PATTERN_LIBRARY["rolling_16ths"]
    check("rolling_16ths has 16 hits in 1 bar",
          len(p.events) == 16, f"-> {len(p.events)}")

    # sustained_4bar spans 4 bars
    p = PATTERN_LIBRARY["sustained_4bar"]
    check("sustained_4bar.bars == 4",
          p.bars == 4, "")
    check("sustained_4bar has 1 event lasting 16 beats",
          len(p.events) == 1 and p.events[0][1] == 16.0,
          f"-> events={p.events}")

    # rolling_16ths_octave has octave_jumps for bar 2
    p = PATTERN_LIBRARY["rolling_16ths_octave"]
    check("rolling_16ths_octave bars=2",
          p.bars == 2, "")
    check("rolling_16ths_octave has octave_jumps for bar-2 events",
          len(p.octave_jumps) == 16, f"-> {len(p.octave_jumps)} octave_jump indices")

    # ── get_pattern() lookup ──
    check("get_pattern returns BassPattern",
          isinstance(get_pattern("offbeat_8ths"), BassPattern), "")
    expect_raises("get_pattern raises KeyError on unknown",
                  KeyError, get_pattern, "not_a_pattern")

    report_and_exit()


if __name__ == "__main__":
    main()
