"""Asset cache behavior — Phase 2A.1.5 tests."""

from __future__ import annotations

from tests._common import build_client, check, expect_status, report_and_exit


_BASE_REQ = {
    "asset_type":   "chord_reharmonizer",
    "asset_params": {"target_chord": "Cmin"},
    "context": {
        "detected_genre":  "progressive_trance",
        "user_key":        "A minor",
        "user_bpm":        138,
        "section":         "drop",
        "variation_count": 3,
    },
}


def test_same_request_returns_cached():
    print("test_same_request_returns_cached")
    client = build_client()
    r1 = client.post("/api/generate_asset", json=_BASE_REQ)
    expect_status("first call returns 200", r1, 200)
    r2 = client.post("/api/generate_asset", json=_BASE_REQ)
    expect_status("second call returns 200", r2, 200)
    urls_1 = [o["download_url"] for o in r1.json()["outputs"]]
    urls_2 = [o["download_url"] for o in r2.json()["outputs"]]
    check("identical download_urls (cached response)",
          urls_1 == urls_2,
          detail=f"first={urls_1}, second={urls_2}")


def test_different_params_not_cached():
    print("\ntest_different_params_not_cached")
    client = build_client()
    r1 = client.post("/api/generate_asset", json=_BASE_REQ)
    req2 = dict(_BASE_REQ)
    req2["asset_params"] = {"target_chord": "Dmin"}
    r2 = client.post("/api/generate_asset", json=req2)
    urls_1 = [o["download_url"] for o in r1.json()["outputs"]]
    urls_2 = [o["download_url"] for o in r2.json()["outputs"]]
    check("different params → different urls",
          urls_1 != urls_2)


def test_different_context_not_cached():
    print("\ntest_different_context_not_cached")
    client = build_client()
    r1 = client.post("/api/generate_asset", json=_BASE_REQ)
    req2 = dict(_BASE_REQ)
    req2 = {**req2, "context": {**req2["context"], "user_key": "G minor"}}
    r2 = client.post("/api/generate_asset", json=req2)
    urls_1 = [o["download_url"] for o in r1.json()["outputs"]]
    urls_2 = [o["download_url"] for o in r2.json()["outputs"]]
    check("different context → different urls",
          urls_1 != urls_2)


def test_different_asset_type_not_cached():
    print("\ntest_different_asset_type_not_cached")
    client = build_client()
    r1 = client.post("/api/generate_asset", json=_BASE_REQ)
    req2 = dict(_BASE_REQ)
    req2["asset_type"]   = "bass_line"
    req2["asset_params"] = {"style_hint": "syncopated"}
    r2 = client.post("/api/generate_asset", json=req2)
    check("different asset_type → fresh result, different urls",
          r1.json()["asset_type"] != r2.json()["asset_type"])


def test_cache_expiry_logic():
    print("\ntest_cache_expiry_logic")
    # Direct unit test of _AssetCache rather than via HTTP — we can
    # manipulate TTL.
    from assets_api import _AssetCache, GenerateAssetRequest, AssetContext

    cache = _AssetCache(ttl_seconds=0)     # immediate expiry
    req = GenerateAssetRequest(
        asset_type="melody_direction",
        asset_params={"mode": "new"},
        context=AssetContext(**_BASE_REQ["context"]),
    )
    key = _AssetCache.request_key(req)
    cache.put(key, {"hello": "world"})
    check("immediate-expiry cache returns None on get",
          cache.get(key) is None)

    cache = _AssetCache(ttl_seconds=3600)
    cache.put(key, {"hello": "world"})
    check("non-expired cache returns stored value",
          cache.get(key) == {"hello": "world"})


def test_request_key_deterministic():
    print("\ntest_request_key_deterministic")
    from assets_api import _AssetCache, GenerateAssetRequest, AssetContext

    req_a = GenerateAssetRequest(
        asset_type="chord_reharmonizer",
        asset_params={"target_chord": "Cmin"},
        context=AssetContext(**_BASE_REQ["context"]),
    )
    req_b = GenerateAssetRequest(
        asset_type="chord_reharmonizer",
        asset_params={"target_chord": "Cmin"},
        context=AssetContext(**_BASE_REQ["context"]),
    )
    check("identical request bodies → identical keys",
          _AssetCache.request_key(req_a) == _AssetCache.request_key(req_b))


def main():
    test_same_request_returns_cached()
    test_different_params_not_cached()
    test_different_context_not_cached()
    test_different_asset_type_not_cached()
    test_cache_expiry_logic()
    test_request_key_deterministic()
    report_and_exit()


if __name__ == "__main__":
    main()
