"""POST /api/generate_asset — Phase 2A.1.5 tests."""

from __future__ import annotations

from tests._common import build_client, check, expect_status, report_and_exit


_CTX_TRANCE = {
    "detected_genre":  "progressive_trance",
    "user_key":        "A minor",
    "user_bpm":        138,
    "section":         "drop",
    "variation_count": 3,
}


def test_chord_reharmonizer_success():
    print("test_chord_reharmonizer_success")
    client = build_client()
    r = client.post("/api/generate_asset", json={
        "asset_type":   "chord_reharmonizer",
        "asset_params": {"target_chord": "Cmin"},
        "context":      _CTX_TRANCE,
    })
    expect_status("chord_reharmonizer returns 200", r, 200)
    body = r.json()
    check("success=True", body.get("success") is True)
    check("asset_type echoed", body.get("asset_type") == "chord_reharmonizer")
    outputs = body.get("outputs") or []
    check("3 variations returned",
          len(outputs) == 3, detail=f"got {len(outputs)}")
    for i, o in enumerate(outputs):
        check(f"v{i+1} has download_url",
              o.get("download_url", "").startswith("/api/download_asset/"))
        check(f"v{i+1} has filename ending .mid",
              o.get("filename", "").endswith(".mid"))
        check(f"v{i+1} has positive size",
              o.get("size_bytes", 0) > 0)
        check(f"v{i+1} has description",
              isinstance(o.get("description"), str) and len(o["description"]) > 0)
    check("metadata.knowledge_base_genre present",
          body.get("metadata", {}).get("knowledge_base_genre") == "progressive_trance")


def test_bass_line_success_with_style_hint():
    print("\ntest_bass_line_success_with_style_hint")
    client = build_client()
    r = client.post("/api/generate_asset", json={
        "asset_type":   "bass_line",
        "asset_params": {"style_hint": "syncopated"},
        "context":      _CTX_TRANCE,
    })
    expect_status("bass_line returns 200", r, 200)
    body = r.json()
    outputs = body.get("outputs") or []
    check("3 bass variations",
          len(outputs) == 3, detail=f"got {len(outputs)}")
    check("asset_type echoed", body["asset_type"] == "bass_line")
    check("all variations have download_url",
          all(o.get("download_url", "").startswith("/api/download_asset/")
                for o in outputs))


def test_bass_line_without_params():
    print("\ntest_bass_line_without_params")
    client = build_client()
    r = client.post("/api/generate_asset", json={
        "asset_type":   "bass_line",
        "asset_params": {},
        "context":      _CTX_TRANCE,
    })
    expect_status("bass_line without params still succeeds (genre defaults)",
                    r, 200)


def test_melody_direction_new_mode():
    print("\ntest_melody_direction_new_mode")
    client = build_client()
    r = client.post("/api/generate_asset", json={
        "asset_type":   "melody_direction",
        "asset_params": {"mode": "new"},
        "context":      _CTX_TRANCE,
    })
    expect_status("melody_direction new returns 200", r, 200)
    body = r.json()
    check("asset_type = melody_direction",
          body["asset_type"] == "melody_direction")
    direction = body.get("direction") or {}
    check("direction has headline",
          isinstance(direction.get("headline"), str) and len(direction["headline"]) > 10)
    check("direction has detailed_direction",
          isinstance(direction.get("detailed_direction"), str)
            and len(direction["detailed_direction"]) > 50)
    check("direction has key_decisions list",
          isinstance(direction.get("key_decisions"), list)
            and len(direction["key_decisions"]) >= 3)
    check("direction has musical_targets",
          isinstance(direction.get("musical_targets"), dict)
            and len(direction["musical_targets"]) > 5)
    check("no outputs[] in melody response", body.get("outputs") is None)


def test_melody_direction_variation_requires_analysis():
    print("\ntest_melody_direction_variation_requires_analysis")
    client = build_client()
    r = client.post("/api/generate_asset", json={
        "asset_type":   "melody_direction",
        "asset_params": {"mode": "variation"},   # missing analysis
        "context":      _CTX_TRANCE,
    })
    expect_status("variation without analysis returns 400", r, 400)


def test_melody_direction_variation_with_analysis():
    print("\ntest_melody_direction_variation_with_analysis")
    client = build_client()
    r = client.post("/api/generate_asset", json={
        "asset_type":   "melody_direction",
        "asset_params": {
            "mode": "variation",
            "source_melody_analysis": {
                "contour_shape":    "arch",
                "note_count":       8,
                "pitch_range":      [60, 76],
                "average_velocity": 95,
                "motivic_seed":     [69, 72, 76],
                "avg_pitch":        69.0,
                "pitch_trajectory": [69, 72, 76, 74, 72, 69, 67, 65],
            },
        },
        "context": _CTX_TRANCE,
    })
    expect_status("variation with analysis returns 200", r, 200)
    body = r.json()
    direction = body.get("direction") or {}
    check("source_analysis surfaced in response",
          isinstance(direction.get("source_analysis"), dict))


# ── Error cases ────────────────────────────────────────────────────────────

def test_unknown_asset_type():
    print("\ntest_unknown_asset_type")
    client = build_client()
    r = client.post("/api/generate_asset", json={
        "asset_type":   "garbage",
        "asset_params": {},
        "context":      _CTX_TRANCE,
    })
    expect_status("unknown asset_type returns 400", r, 400)


def test_chord_reharmonizer_missing_target_chord():
    print("\ntest_chord_reharmonizer_missing_target_chord")
    client = build_client()
    r = client.post("/api/generate_asset", json={
        "asset_type":   "chord_reharmonizer",
        "asset_params": {},
        "context":      _CTX_TRANCE,
    })
    expect_status("missing target_chord returns 400", r, 400)


def test_chord_reharmonizer_invalid_chord():
    print("\ntest_chord_reharmonizer_invalid_chord")
    client = build_client()
    r = client.post("/api/generate_asset", json={
        "asset_type":   "chord_reharmonizer",
        "asset_params": {"target_chord": "ZZZZ"},
        "context":      _CTX_TRANCE,
    })
    expect_status("invalid target_chord returns 400", r, 400)


def test_invalid_context_key():
    print("\ntest_invalid_context_key")
    client = build_client()
    r = client.post("/api/generate_asset", json={
        "asset_type":   "chord_reharmonizer",
        "asset_params": {"target_chord": "Cmin"},
        "context": {
            "detected_genre":  "progressive_trance",
            "user_key":        "nonsense key",       # invalid
            "user_bpm":        138,
            "section":         "drop",
            "variation_count": 3,
        },
    })
    check("invalid user_key rejected (422 or 500)",
          r.status_code in (400, 422, 500),
          detail=f"got {r.status_code}")


def test_unknown_genre_rejected():
    print("\ntest_unknown_genre_rejected")
    client = build_client()
    r = client.post("/api/generate_asset", json={
        "asset_type":   "chord_reharmonizer",
        "asset_params": {"target_chord": "Cmin"},
        "context": {
            "detected_genre":  "hardstyle",     # not in KB
            "user_key":        "A minor",
            "user_bpm":        138,
            "section":         "drop",
            "variation_count": 3,
        },
    })
    check("unknown genre fails request (4xx/5xx)",
          r.status_code >= 400,
          detail=f"got {r.status_code}")


def main():
    test_chord_reharmonizer_success()
    test_bass_line_success_with_style_hint()
    test_bass_line_without_params()
    test_melody_direction_new_mode()
    test_melody_direction_variation_requires_analysis()
    test_melody_direction_variation_with_analysis()
    test_unknown_asset_type()
    test_chord_reharmonizer_missing_target_chord()
    test_chord_reharmonizer_invalid_chord()
    test_invalid_context_key()
    test_unknown_genre_rejected()
    report_and_exit()


if __name__ == "__main__":
    main()
