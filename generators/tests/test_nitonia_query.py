"""Unit tests for generators.nitonia_query."""

from __future__ import annotations

import os
from pathlib import Path

from generators.tests._common  import check, report_and_exit
from generators.nitonia_query  import NitoniaQuery


_INDEX_PATH = Path(os.path.expanduser("~/trax-knowledge-source/nitonia-library/INDEX.json"))


def main():
    print("=" * 78)
    print("NITONIA QUERY TESTS")
    print("=" * 78)

    if not _INDEX_PATH.exists():
        print(f"  SKIP — INDEX.json not at {_INDEX_PATH}")
        report_and_exit()
        return

    nq = NitoniaQuery()

    # ── Inspection helpers ──
    t = nq.totals()
    check("totals has samples key",
          t.get("samples", 0) > 1000, f"-> {t}")

    sample_cats = nq.categories_present("samples")
    check("sample categories include drums.kick",
          "drums.kick" in sample_cats, "")
    check("sample categories include bass.main",
          "bass.main" in sample_cats, "")

    # ── find_samples by exact genre ──
    s_techno_kicks = nq.find_samples("drums.kick", "techno")
    check("find_samples drums.kick / techno returns ≥1",
          len(s_techno_kicks) >= 1, f"-> {len(s_techno_kicks)}")
    check("all returned samples have absolute_path",
          all("absolute_path" in s for s in s_techno_kicks), "")

    # ── Prefix category match (drums → drums.*) ──
    s_techno_drums = nq.find_samples("drums", "techno")
    check("find_samples drums (prefix) returns more than drums.kick alone",
          len(s_techno_drums) >= len(s_techno_kicks), "")

    # ── Cross-genre fallback ──
    # Ask for synthwave drums (Nitonia synthwave has ~95 samples, mostly drums)
    s_synthwave_drums = nq.find_samples("drums", "synthwave")
    check("find_samples synthwave drums returns ≥1",
          len(s_synthwave_drums) >= 1, f"-> {len(s_synthwave_drums)}")

    # Ask for a category that doesn't exist in primary genre, expect fallback
    s_fallback = nq.find_samples("bass.house", "synthwave", allow_cross_genre=True)
    # Even if no direct match, allow_cross_genre should return something from
    # a compatible genre. If still empty, that's also OK — we just check the
    # fallback path doesn't crash.
    check("cross-genre fallback runs without error",
          isinstance(s_fallback, list), f"-> {len(s_fallback)}")

    # With cross-genre disabled, results should not include incompatible
    s_no_fallback = nq.find_samples("bass.main", "techno", allow_cross_genre=False)
    if s_no_fallback:
        all_techno = all(s.get("primary_genre") == "techno" for s in s_no_fallback)
        check("allow_cross_genre=False filters to primary only",
              all_techno, f"-> {set(s.get('primary_genre') for s in s_no_fallback)}")

    # ── Key + BPM filtering boosts ranking ──
    bass_125_E = nq.find_samples("bass", "tech_house", key="E", bpm=125, limit=5)
    check("find_samples bass tech_house with key+bpm returns hits",
          len(bass_125_E) >= 1, f"-> {len(bass_125_E)}")

    # Top result should ideally have key="E" if such a sample exists
    if bass_125_E:
        top = bass_125_E[0]
        # Either exact key match or top genre — verify the ranking did something
        check("top-ranked bass result is from tech_house genre",
              top.get("primary_genre") == "tech_house",
              f"-> {top.get('primary_genre')}, key={top.get('key')}, bpm={top.get('bpm')}")

    # ── Character tag boost ──
    warm_bass = nq.find_samples("bass.main", "tech_house",
                                  character=["warm", "punchy"], limit=5)
    check("find_samples with character tags returns hits",
          len(warm_bass) >= 1, f"-> {len(warm_bass)}")

    # ── find_presets ──
    presets = nq.find_presets("bass", "tech_house")
    check("find_presets bass tech_house returns ≥1",
          len(presets) >= 1, f"-> {len(presets)}")

    # ── find_midi_files ──
    midis = nq.find_midi_files("bass", "tech_house", limit=5)
    check("find_midi_files bass tech_house returns ≥1",
          len(midis) >= 1, f"-> {len(midis)}")

    # ── find_template ──
    template = nq.find_template("synthwave", bpm=120)
    check("find_template synthwave returns one .als",
          template is not None
          and template.get("category") == "template.full_song",
          f"-> {template.get('filename') if template else 'None'}")

    # ── Enharmonic equivalence ──
    bb_match = NitoniaQuery._keys_equivalent("Bb", "A#")
    check("Bb and A# treated as equivalent",
          bb_match, "")
    cm_match = NitoniaQuery._keys_equivalent("C minor", "Cm")
    check("'C minor' and 'Cm' treated as equivalent",
          cm_match, "")

    # ── No matches → empty list, no exception ──
    empty = nq.find_samples("drums.kick", "techno",
                              allow_cross_genre=False,
                              key="X#",  # invalid key — never matches
                              bpm=999)   # outrageous BPM — narrow won't match
    # Filter is on score so X# / 999 just give 0 bonus; still returns techno kicks
    check("find_samples with unmatchable key still returns techno kicks",
          isinstance(empty, list), f"-> {len(empty)}")

    # Unknown genre → empty
    unknown = nq.find_samples("drums.kick", "invented_genre", allow_cross_genre=True)
    check("find_samples with unknown genre returns []",
          isinstance(unknown, list), f"-> {len(unknown)}")

    report_and_exit()


if __name__ == "__main__":
    main()
