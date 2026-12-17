"""End-to-end smoke — Phase 2A.1.5.

Boots the FastAPI app in-process, simulates the frontend producer flow:
  1. POST /api/generate_asset with a chord_reharmonizer roadmap item
  2. POST /api/generate_asset with a bass_line roadmap item
  3. POST /api/generate_asset with a melody_direction roadmap item
  4. GET each download URL — verify MIDI file content
  5. Verify the static frontend was updated (sniff for new asset-modal markup)

This isn't a unit test — it's the producer's actual click path through the
backend, end-to-end, no mocks.
"""

from __future__ import annotations

from pathlib import Path

from tests._common import build_client, check, expect_status, report_and_exit


_CTX = {
    "detected_genre":  "progressive_trance",
    "user_key":        "G minor",
    "user_bpm":        128,
    "section":         "drop",
    "variation_count": 3,
}


def test_full_producer_flow():
    print("test_full_producer_flow")
    client = build_client()

    # ── Step 1: chord_reharmonizer ─────────────────────────────────────
    r1 = client.post("/api/generate_asset", json={
        "asset_type":   "chord_reharmonizer",
        "asset_params": {"target_chord": "Gmin"},
        "context":      _CTX,
    })
    expect_status("chord_reharmonizer success", r1, 200)
    body1 = r1.json()
    check("chord_reharmonizer has 3 outputs", len(body1["outputs"]) == 3)

    # ── Step 2: bass_line ──────────────────────────────────────────────
    r2 = client.post("/api/generate_asset", json={
        "asset_type":   "bass_line",
        "asset_params": {"style_hint": "syncopated"},
        "context":      _CTX,
    })
    expect_status("bass_line success", r2, 200)
    body2 = r2.json()
    check("bass_line has 3 outputs", len(body2["outputs"]) == 3)

    # ── Step 3: melody_direction ───────────────────────────────────────
    r3 = client.post("/api/generate_asset", json={
        "asset_type":   "melody_direction",
        "asset_params": {"mode": "new"},
        "context":      _CTX,
    })
    expect_status("melody_direction success", r3, 200)
    body3 = r3.json()
    direction = body3.get("direction") or {}
    check("melody_direction has headline", bool(direction.get("headline")))
    check("melody_direction has musical_targets",
          isinstance(direction.get("musical_targets"), dict))

    # ── Step 4: download MIDI files via signed URLs ────────────────────
    for label, body in [("chord", body1), ("bass", body2)]:
        for o in body["outputs"]:
            dl = client.get(o["download_url"])
            check(f"{label} v{o['variation_index']} downloads 200",
                  dl.status_code == 200, detail=f"got {dl.status_code}")
            check(f"{label} v{o['variation_index']} starts with MThd",
                  dl.content[:4] == b"MThd")
            check(f"{label} v{o['variation_index']} content-type ok",
                  dl.headers.get("content-type", "").startswith("audio/midi"))

    # ── Step 5: frontend integration markers exist in static/index.html ─
    static = Path("static/index.html").read_text()
    for marker in (
        "rm-asset-row",
        "_rmAssetButtonsHtml",
        "onRmAssetClick",
        "_showAssetModal",
        "asset-modal-backdrop",
        "/api/generate_asset",
        "Generate Chord MIDI",
        "Generate Bass MIDI",
        "Show Direction",
    ):
        check(f"frontend has marker {marker!r}", marker in static)


def test_system_prompt_includes_contract():
    print("\ntest_system_prompt_includes_contract")
    prompt = Path("analyzer.py").read_text()
    for marker in (
        "GENERATABLE_ASSETS RULES",
        "chord_reharmonizer",
        "bass_line",
        "melody_direction",
        "generatable_assets",
        "target_chord",
        "style_hint",
    ):
        check(f"SYSTEM_PROMPT mentions {marker!r}", marker in prompt)


def main():
    test_full_producer_flow()
    test_system_prompt_includes_contract()
    report_and_exit()


if __name__ == "__main__":
    main()
