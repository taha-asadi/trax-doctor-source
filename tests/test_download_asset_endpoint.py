"""GET /api/download_asset/{token} — Phase 2A.1.5 tests."""

from __future__ import annotations

import time

from tests._common import build_client, check, expect_status, report_and_exit


_CTX = {
    "detected_genre":  "progressive_trance",
    "user_key":        "A minor",
    "user_bpm":        138,
    "section":         "drop",
    "variation_count": 3,
}


def _generate_chord(client):
    return client.post("/api/generate_asset", json={
        "asset_type":   "chord_reharmonizer",
        "asset_params": {"target_chord": "Cmin"},
        "context":      _CTX,
    })


def test_valid_token_returns_midi():
    print("test_valid_token_returns_midi")
    client = build_client()
    r = _generate_chord(client)
    body = r.json()
    url = body["outputs"][0]["download_url"]
    download = client.get(url)
    expect_status("download returns 200", download, 200)
    check("content-type is audio/midi",
          download.headers.get("content-type", "").startswith("audio/midi"))
    check("content-disposition is attachment",
          "attachment" in download.headers.get("content-disposition", "").lower())
    check("body starts with MIDI magic 'MThd'",
          download.content[:4] == b"MThd",
          detail=f"first 4 bytes: {download.content[:4]!r}")
    check("body is non-trivial size",
          len(download.content) > 50,
          detail=f"size={len(download.content)}")


def test_invalid_token_format():
    print("\ntest_invalid_token_format")
    client = build_client()
    r = client.get("/api/download_asset/not-a-real-token")
    expect_status("malformed token returns 403", r, 403)


def test_invalid_signature():
    print("\ntest_invalid_signature")
    client = build_client()
    r = _generate_chord(client)
    url = r.json()["outputs"][0]["download_url"]
    # Tamper with signature
    bad_url = url.rsplit(".", 1)[0] + ".0000000000000000"
    download = client.get(bad_url)
    expect_status("tampered signature returns 403", download, 403)


def test_unknown_token_id():
    print("\ntest_unknown_token_id")
    client = build_client()
    r = _generate_chord(client)
    url = r.json()["outputs"][0]["download_url"]
    sig = url.rsplit(".", 1)[1]
    # Use the same signature with a different id (won't HMAC-match either,
    # but verify the missing-record path doesn't crash)
    bad_url = f"/api/download_asset/unknown_token_id.{sig}"
    download = client.get(bad_url)
    check("unknown id returns 403 or 404",
          download.status_code in (403, 404),
          detail=f"got {download.status_code}")


def test_two_separate_files_have_distinct_tokens():
    print("\ntest_two_separate_files_have_distinct_tokens")
    client = build_client()
    r = _generate_chord(client)
    outputs = r.json()["outputs"]
    tokens = [o["download_url"].split("/")[-1] for o in outputs]
    check("3 unique tokens", len(set(tokens)) == 3)


def test_download_after_token_store_reset_rejected():
    print("\ntest_download_after_token_store_reset_rejected")
    client = build_client()
    r = _generate_chord(client)
    url = r.json()["outputs"][0]["download_url"]
    # Wipe the store (simulates token aging out + cleanup). The new store
    # has a fresh HMAC secret so the old token's signature won't validate;
    # either 403 (sig mismatch) or 404 (record missing) is acceptable —
    # both correctly reject the stale token.
    import assets_api
    assets_api._TOKEN_STORE.shutdown()
    assets_api._TOKEN_STORE = assets_api._DownloadTokenStore()
    download = client.get(url)
    check("post-reset download rejected (403 or 404)",
          download.status_code in (403, 404),
          detail=f"got {download.status_code}")


def main():
    test_valid_token_returns_midi()
    test_invalid_token_format()
    test_invalid_signature()
    test_unknown_token_id()
    test_two_separate_files_have_distinct_tokens()
    test_download_after_token_store_reset_rejected()
    report_and_exit()


if __name__ == "__main__":
    main()
