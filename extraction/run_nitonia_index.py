"""CLI runner for the Nitonia library indexer.

Walks ~/trax-knowledge-source/nitonia-library/, builds INDEX.json, prints
a summary of totals + category distribution + unmatched filenames.

Run: python -m extraction.run_nitonia_index
Add: --with-durations  to compute WAV duration for every sample (slower)
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from extraction.nitonia_indexer import build_index, NITONIA_ROOT, DEFAULT_OUTPUT


def _print_summary(idx: dict) -> None:
    print("=" * 78)
    print(f"NITONIA LIBRARY INDEX  v{idx.get('version')}")
    print("=" * 78)
    t = idx["totals"]
    print(f"  source_root:       {idx['source_root']}")
    print(f"  generated_at:      {idx['generated_at']}")
    print(f"  samples (.wav):    {t['samples']}")
    print(f"  presets (.fxp):    {t['presets']}")
    print(f"  midi_files (.mid): {t['midi_files']}")
    print(f"  ableton_projects:  {t['ableton_projects']}")

    print(f"\n  Sample category distribution (top 20):")
    for cat, n in list(idx["category_distribution"]["samples"].items())[:20]:
        print(f"    {n:5d}  {cat}")

    print(f"\n  Preset category distribution (top 20):")
    for cat, n in list(idx["category_distribution"]["presets"].items())[:20]:
        print(f"    {n:5d}  {cat}")

    print(f"\n  MIDI category distribution (top 20):")
    for cat, n in list(idx["category_distribution"]["midi_files"].items())[:20]:
        print(f"    {n:5d}  {cat}")

    print(f"\n  Sample genre distribution:")
    for g, n in idx["genre_distribution"]["samples"].items():
        print(f"    {n:5d}  {g!r}")

    print(f"\n  Preset genre distribution:")
    for g, n in idx["genre_distribution"]["presets"].items():
        print(f"    {n:5d}  {g!r}")

    print(f"\n  Unmatched filenames: {idx['unmatched_count']}")
    if idx["unmatched_filenames"]:
        print(f"  First 20 unmatched (review for taxonomy expansion):")
        for u in idx["unmatched_filenames"][:20]:
            print(f"    {u['filename']}  (in {u['path']})")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--with-durations", action="store_true",
                        help="Compute WAV duration for each sample (slower)")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT,
                        help=f"Output path (default: {DEFAULT_OUTPUT})")
    parser.add_argument("--root", type=Path, default=NITONIA_ROOT,
                        help=f"Library root (default: {NITONIA_ROOT})")
    args = parser.parse_args()

    if not args.root.exists():
        print(f"ERROR: library root not found: {args.root}", file=sys.stderr)
        sys.exit(2)

    started = time.time()
    idx = build_index(
        root=args.root,
        output_path=args.output,
        compute_wav_durations=args.with_durations,
    )
    elapsed = time.time() - started

    _print_summary(idx)
    print()
    print(f"  Elapsed: {elapsed:.1f}s")
    print(f"  Written: {args.output} ({args.output.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
