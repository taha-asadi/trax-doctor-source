"""Unit tests for generators.output_writers."""

from __future__ import annotations

import tempfile
from pathlib import Path

import mido

from generators.tests._common  import check, expect_raises, report_and_exit
from generators.output_modes   import NotImplementedYetError, OutputMode
from generators.output_writers import (
    NoteEvent, TICKS_PER_BEAT,
    write_midi, write_audio, write_ableton, write_preset,
    _to_mido_key,
)


def main():
    print("=" * 78)
    print("OUTPUT WRITERS TESTS")
    print("=" * 78)

    # ── NoteEvent validation ──
    n = NoteEvent(pitch=60, start_tick=0, duration_ticks=480, velocity=100)
    check("NoteEvent valid construction",
          n.pitch == 60 and n.velocity == 100, "")
    expect_raises("NoteEvent pitch=128 raises ValueError", ValueError,
                  NoteEvent, pitch=128, start_tick=0, duration_ticks=480, velocity=100)
    expect_raises("NoteEvent start_tick=-1 raises ValueError", ValueError,
                  NoteEvent, pitch=60, start_tick=-1, duration_ticks=480, velocity=100)
    expect_raises("NoteEvent duration=0 raises ValueError", ValueError,
                  NoteEvent, pitch=60, start_tick=0, duration_ticks=0, velocity=100)

    # ── Key conversion ──
    check("_to_mido_key('G minor') → 'Gm'",  _to_mido_key("G minor") == "Gm", "")
    check("_to_mido_key('C major') → 'C'",   _to_mido_key("C major") == "C", "")
    check("_to_mido_key('F#m')   → 'F#m'",   _to_mido_key("F#m")    == "F#m", "")
    check("_to_mido_key('Bb')    → 'Bb'",    _to_mido_key("Bb")     == "Bb", "")
    check("_to_mido_key('bogus') → None",    _to_mido_key("bogus")  is None, "")

    # ── MIDI write + read roundtrip ──
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "out.mid"
        notes = [
            NoteEvent(pitch=60, start_tick=0,           duration_ticks=TICKS_PER_BEAT, velocity=100),
            NoteEvent(pitch=64, start_tick=TICKS_PER_BEAT,   duration_ticks=TICKS_PER_BEAT, velocity=100),
            NoteEvent(pitch=67, start_tick=TICKS_PER_BEAT*2, duration_ticks=TICKS_PER_BEAT, velocity=110),
        ]
        out = write_midi(notes, key="C major", bpm=128, output_path=path,
                          track_name="test")
        check("write_midi returns absolute path",
              out.is_absolute() and out.exists(), f"-> {out}")

        # Mido can re-parse it
        mid = mido.MidiFile(str(out))
        check("mido re-parses written file",
              mid.ticks_per_beat == TICKS_PER_BEAT,
              f"-> tpb={mid.ticks_per_beat}")
        check("written file has exactly 1 track",
              len(mid.tracks) == 1, f"-> {len(mid.tracks)} tracks")

        # Count note_on events
        n_on = sum(1 for msg in mid.tracks[0]
                    if msg.type == "note_on" and msg.velocity > 0)
        check("3 note_on events round-tripped",
              n_on == 3, f"-> {n_on} note_on events")

        # Tempo set correctly
        tempo_msg = next((m for m in mid.tracks[0] if m.type == "set_tempo"), None)
        check("set_tempo meta present",
              tempo_msg is not None, "")
        if tempo_msg:
            roundtrip_bpm = mido.tempo2bpm(tempo_msg.tempo)
            check("BPM round-trip ≈ 128",
                  abs(roundtrip_bpm - 128) < 0.01,
                  f"-> {roundtrip_bpm}")

        # Key signature meta present
        ks = next((m for m in mid.tracks[0] if m.type == "key_signature"), None)
        check("key_signature meta written for C major",
              ks is not None and ks.key == "C", f"-> {ks}")

    # ── BPM validation ──
    expect_raises("write_midi bpm=0 raises ValueError", ValueError,
                  write_midi, [], key="C", bpm=0, output_path=Path("/tmp/x.mid"))

    # ── Audio/preset/ableton stubs raise NotImplementedYetError ──
    expect_raises("write_audio raises NotImplementedYetError",
                  NotImplementedYetError, write_audio)
    expect_raises("write_preset raises NotImplementedYetError",
                  NotImplementedYetError, write_preset)
    expect_raises("write_ableton raises NotImplementedYetError",
                  NotImplementedYetError, write_ableton)

    # Error messages mention the right mode
    try:
        write_audio()
    except NotImplementedYetError as exc:
        check("write_audio error message names AUDIO",
              exc.mode == OutputMode.AUDIO.value, f"-> {exc.mode}")
    try:
        write_preset()
    except NotImplementedYetError as exc:
        check("write_preset error message names PRESET",
              exc.mode == OutputMode.PRESET.value, f"-> {exc.mode}")
    try:
        write_ableton()
    except NotImplementedYetError as exc:
        check("write_ableton error message names ABLETON",
              exc.mode == OutputMode.ABLETON.value, f"-> {exc.mode}")

    report_and_exit()


if __name__ == "__main__":
    main()
