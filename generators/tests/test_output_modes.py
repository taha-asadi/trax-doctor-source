"""Unit tests for generators.output_modes."""

from __future__ import annotations

from generators.tests._common import check, expect_raises, report_and_exit
from generators.output_modes  import (
    NotImplementedYetError, OutputMode, SUPPORTED_OUTPUT_MODES,
)


def main():
    print("=" * 78)
    print("OUTPUT MODES TESTS")
    print("=" * 78)

    # Enum membership
    check("OutputMode has 4 members",
          len(list(OutputMode)) == 4,
          f"-> {[m.value for m in OutputMode]}")
    check("OutputMode.MIDI value is 'midi'",
          OutputMode.MIDI.value == "midi", "")
    check("OutputMode values include audio/preset/ableton",
          {m.value for m in OutputMode} == {"midi", "audio", "preset", "ableton"}, "")

    # Phase 2A.1 supported set
    check("SUPPORTED_OUTPUT_MODES is exactly {MIDI}",
          SUPPORTED_OUTPUT_MODES == {OutputMode.MIDI}, "")

    # OutputMode("string") coercion
    check("OutputMode('midi') coerces to enum",
          OutputMode("midi") == OutputMode.MIDI, "")
    expect_raises("OutputMode('not_a_mode') raises ValueError",
                  ValueError, OutputMode, "not_a_mode")

    # NotImplementedYetError messaging
    try:
        raise NotImplementedYetError(OutputMode.AUDIO)
    except NotImplementedYetError as exc:
        check("NotImplementedYetError message names mode + Remix",
              "audio" in str(exc) and "Remix" in str(exc), f"-> {exc}")
        check("NotImplementedYetError exposes .mode",
              exc.mode == "audio", f"-> {exc.mode!r}")

    # It's a subclass of NotImplementedError so generic handlers catch it
    try:
        raise NotImplementedYetError(OutputMode.PRESET)
    except NotImplementedError as exc:
        check("NotImplementedYetError caught by NotImplementedError handler",
              True, "")

    # Accepts string mode too (defensive against API callers passing raw strings)
    try:
        raise NotImplementedYetError("ableton")
    except NotImplementedYetError as exc:
        check("NotImplementedYetError accepts str mode",
              exc.mode == "ableton", f"-> {exc.mode!r}")

    report_and_exit()


if __name__ == "__main__":
    main()
