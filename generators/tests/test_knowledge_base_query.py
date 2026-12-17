"""Unit tests for generators.knowledge_base_query."""

from __future__ import annotations

import tempfile
from pathlib import Path

from generators.tests._common         import check, report_and_exit
from generators.knowledge_base_query  import KnowledgeBaseQuery


def main():
    print("=" * 78)
    print("KNOWLEDGE BASE QUERY TESTS")
    print("=" * 78)

    kb = KnowledgeBaseQuery()  # uses repo's knowledge_base/

    check("known_genres loaded from manifest",
          len(kb.known_genres) >= 19,
          f"-> {len(kb.known_genres)} genres")

    check("low_sample_genres loaded from manifest",
          isinstance(kb.low_sample_genres, set), "")

    # ── Genre signatures ──
    sig = kb.get_genre_signature("progressive_trance")
    check("progressive_trance signature has sample_count",
          sig.get("sample_count", 0) > 0,
          f"-> sample_count={sig.get('sample_count')}")
    check("progressive_trance signature has top_progression",
          sig.get("top_progression") is not None,
          f"-> {sig.get('top_progression')}")
    check("progressive_trance modal_color = natural_minor",
          sig.get("modal_color") == "natural_minor",
          f"-> {sig.get('modal_color')}")

    # ── Common progressions ──
    progs = kb.get_common_progressions("progressive_trance", min_frequency=0.05)
    check("progressive_trance common_progressions returns list",
          isinstance(progs, list) and len(progs) > 0,
          f"-> {len(progs)} progressions")

    # Section filter
    drop_progs = kb.get_common_progressions("progressive_trance", section="drop",
                                              min_frequency=0.05)
    check("section filter returns subset",
          len(drop_progs) <= len(progs),
          f"-> {len(drop_progs)} vs {len(progs)} total")

    # ── Rhythmic profile by element ──
    bass_rhythm = kb.get_rhythmic_profile("progressive_trance", element="bass")
    check("rhythmic_profile bass returns dict or None",
          bass_rhythm is None or "sample_count" in bass_rhythm,
          f"-> {bass_rhythm.get('sample_count') if bass_rhythm else 'None'}")

    # ── Voice leading ──
    vl = kb.get_voice_leading_patterns("progressive_trance", min_frequency=0.02)
    check("voice_leading returns list",
          isinstance(vl, list), "")

    # ── Melodic contour ──
    mc = kb.get_melodic_contour_patterns("progressive_trance")
    check("melodic_contour returns list",
          isinstance(mc, list), "")

    # ── Structural template ──
    st = kb.get_structural_template("progressive_trance")
    check("structural_template returns dict",
          st is not None and "total_bars_norm" in st, "")

    # ── Transition patterns ──
    tp = kb.get_transition_patterns("progressive_trance")
    check("transition_patterns by_section_pair is dict",
          isinstance(tp, dict), "")

    # ── Production pattern ──
    pp = kb.get_production_pattern("progressive_trance")
    check("production_pattern returns dict for owned-heavy genre",
          pp is not None and "master_limiter_pct" in pp, "")

    # ── low_sample handling ──
    check("dance_pop is_low_sample",
          kb.is_low_sample("dance_pop"),
          f"-> low_sample_genres = {kb.low_sample_genres}")
    check("progressive_trance is NOT low_sample",
          not kb.is_low_sample("progressive_trance"), "")

    fb = kb.get_fallback_genre("dance_pop")
    check("dance_pop fallback resolves to a known non-low-sample genre",
          fb is not None and fb in kb.known_genres and not kb.is_low_sample(fb),
          f"-> {fb}")

    # ── Missing-file handling ──
    fake_pp = kb.get_production_pattern("trance")  # community-midi only — no production_pattern.json
    # The trance bucket DOES have production data (from the 2 reference files
    # in the Trance folder) so this will be non-None. We're just checking
    # the method doesn't crash on a sparse-data genre.
    check("production_pattern on trance bucket doesn't crash",
          fake_pp is None or isinstance(fake_pp, dict),
          f"-> {'dict' if fake_pp else 'None'}")

    # ── Constructor with custom path ──
    with tempfile.TemporaryDirectory() as d:
        custom_kb = KnowledgeBaseQuery(Path(d))
        check("KB with empty path constructs without crash",
              custom_kb.known_genres == set(),
              f"-> {custom_kb.known_genres}")

    report_and_exit()


if __name__ == "__main__":
    main()
