"""Shared test helpers — minimal pass/fail tracker so we don't depend on pytest."""

from __future__ import annotations

import os
import sys
from pathlib import Path

# Make the repo root importable so test files can `from generators import ...`
sys.path.insert(0, os.path.expanduser("~/trax-doctor"))


_results: list[tuple[str, bool, str]] = []


def check(case: str, cond: bool, detail: str = "") -> None:
    _results.append((case, cond, detail))
    mark = "PASS" if cond else "FAIL"
    print(f"  [{mark}] {case}  {detail}")


def expect_raises(case: str, exc_type, fn, *args, **kwargs) -> None:
    try:
        fn(*args, **kwargs)
        check(case, False, f"expected {exc_type.__name__}, none raised")
    except exc_type as exc:
        check(case, True, f"raised {exc_type.__name__}: {exc}")
    except Exception as exc:
        check(case, False, f"expected {exc_type.__name__}, got {type(exc).__name__}: {exc}")


def report_and_exit() -> None:
    total  = len(_results)
    passed = sum(1 for _, ok, _ in _results if ok)
    print()
    print("=" * 78)
    print(f"RESULT: {passed}/{total} assertions passed")
    print("=" * 78)
    if passed != total:
        print("\nFailures:")
        for case, ok, detail in _results:
            if not ok:
                print(f"  {case}: {detail}")
        sys.exit(1)
