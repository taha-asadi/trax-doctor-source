"""Structure detection — Phase 2A.3 tests."""

from __future__ import annotations

from tests._common         import check, report_and_exit
from tests._audio_fixtures import make_test_track, write_temp_wav

from audio_analysis.audio_loader import AudioLoader
from audio_analysis.structure_detection import detect_structure


def _structure_for(duration: float = 15.0):
    samples = make_test_track(stereo=False, duration=duration)
    with write_temp_wav(samples, 44100) as path:
        af = AudioLoader().load_audio(path)
        return af, detect_structure(af)


def test_produces_sections():
    print("test_produces_sections")
    _, S = _structure_for()
    check("≥1 section produced", S.total_sections >= 1)
    check("≥1 section in list", len(S.sections) >= 1)


def test_sections_cover_track():
    print("\ntest_sections_cover_track")
    af, S = _structure_for()
    # First section starts at ~0; last section ends ≤ duration.
    first = S.sections[0]
    last  = S.sections[-1]
    check("first section starts at 0",
          first.start_time_sec < 0.5,
          detail=f"got {first.start_time_sec}")
    check("last section ends near track end",
          abs(last.end_time_sec - af.duration_seconds) < 1.0,
          detail=f"end={last.end_time_sec}, duration={af.duration_seconds}")


def test_loud_middle_flagged_as_drop():
    print("\ntest_loud_middle_flagged_as_drop")
    _, S = _structure_for()
    # The loud middle (5-10s) should produce at least one section labeled
    # "drop" or "build" (high-energy labels).
    high_energy_section_types = {"drop", "build"}
    has_high_energy = any(s.section_type in high_energy_section_types
                            for s in S.sections)
    check("≥1 high-energy section detected", has_high_energy,
          detail=f"types={[s.section_type for s in S.sections]}")


def test_section_durations_positive():
    print("\ntest_section_durations_positive")
    _, S = _structure_for()
    check("all section durations > 0",
          all(s.duration_sec > 0 for s in S.sections))


def test_energy_levels_normalized():
    print("\ntest_energy_levels_normalized")
    _, S = _structure_for()
    energies = [s.energy_level for s in S.sections]
    check("energies in [0, 1]",
          all(0.0 <= e <= 1.0 for e in energies))
    check("max energy near 1.0 (loudest section)",
          max(energies) > 0.8,
          detail=f"max={max(energies)}")


def main():
    test_produces_sections()
    test_sections_cover_track()
    test_loud_middle_flagged_as_drop()
    test_section_durations_positive()
    test_energy_levels_normalized()
    report_and_exit()


if __name__ == "__main__":
    main()
