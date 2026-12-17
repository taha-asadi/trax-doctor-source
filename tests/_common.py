"""Shared helpers for backend asset-endpoint tests."""

from __future__ import annotations

import os
import sys
from pathlib import Path

# Repo root on sys.path so `import main`, `import assets_api` work.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


_results: list[tuple[str, bool, str]] = []


def check(case: str, cond: bool, detail: str = "") -> None:
    _results.append((case, cond, detail))
    mark = "PASS" if cond else "FAIL"
    print(f"  [{mark}] {case}  {detail}")


def expect_status(case: str, response, expected: int) -> None:
    actual = response.status_code
    body = response.text[:200] if hasattr(response, "text") else ""
    check(case, actual == expected,
          detail=f"expected {expected}, got {actual}. body={body!r}")


def expect_raises(case: str, exc_type, fn, *args, **kwargs) -> None:
    """Pass when `fn(*args, **kwargs)` raises `exc_type` (or a subclass)."""
    try:
        fn(*args, **kwargs)
        check(case, False, detail=f"expected {exc_type.__name__}, no exception raised")
    except exc_type as exc:
        check(case, True, detail=f"raised {exc_type.__name__}: {exc}")
    except Exception as exc:
        check(case, False,
              detail=f"expected {exc_type.__name__}, got {type(exc).__name__}: {exc}")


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


def build_client(api_key: str | None = None):
    """Build a fastapi.testclient.TestClient bound to a fresh app.

    Resets the asset cache + tmpdir so each test file starts clean. By
    default unsets TRAX_API_KEY so tests don't depend on a server secret;
    pass `api_key` to test the authenticated path explicitly.
    """
    from fastapi.testclient import TestClient
    import assets_api

    assets_api.reset_for_tests()

    # Re-import main so the app picks up the fresh asset_api singletons.
    # main.py's `load_dotenv()` runs on import and will re-populate
    # TRAX_API_KEY from .env, so we pop afterward (the check reads env
    # on every request, not at import time).
    if "main" in sys.modules:
        del sys.modules["main"]
    import main

    if api_key is None:
        os.environ.pop("TRAX_API_KEY", None)
    else:
        os.environ["TRAX_API_KEY"] = api_key

    return TestClient(main.app)
