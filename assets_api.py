"""Asset generation API — Phase 2A.1.5.

Routes /api/generate_asset and /api/download_asset/{token}. Three asset
types are supported:

  chord_reharmonizer  — MIDI variations of a target chord voicing
  bass_line           — MIDI bass-line variations
  melody_direction    — structured prose direction (no MIDI)

The endpoint is stateless: callers supply context (genre/key/bpm/section)
+ asset_params on each request. Results are cached by request-content hash
for 1 hour so a producer clicking the same button twice doesn't recompute.

MIDI artifacts are written to a per-process temp directory and served via
short-lived signed tokens (24h TTL) at /api/download_asset/{token}. Tokens
are HMAC-signed against a server secret and contain the artifact path +
expiry, so we don't have to keep state for the token itself — but we DO
keep an in-process registry so we can clean up stale files on access.

ADR-019: single endpoint routes by asset_type; future generators slot in
without API surface changes.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import secrets
import shutil
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, field_validator

from generators import (
    BassGenerator, ChordReharmonizer, GenerationContext, MelodyDirection,
    OutputMode,
)
from generators.chord_parser     import ChordParseError
from generators.melody_direction import (
    MelodyDirectionError, MODE_NEW, MODE_REIMAGINE, MODE_VARIATION,
)


logger = logging.getLogger(__name__)


# ── Constants ──────────────────────────────────────────────────────────────

ASSET_TYPE_CHORD   = "chord_reharmonizer"
ASSET_TYPE_BASS    = "bass_line"
ASSET_TYPE_MELODY  = "melody_direction"
ALL_ASSET_TYPES    = (ASSET_TYPE_CHORD, ASSET_TYPE_BASS, ASSET_TYPE_MELODY)
MIDI_ASSET_TYPES   = {ASSET_TYPE_CHORD, ASSET_TYPE_BASS}

# 1-hour result cache; producer clicking the same button twice within an
# hour gets the same artifact set (same token URLs, same paths).
_CACHE_TTL_SECONDS    = 60 * 60
# 24-hour download token TTL — long enough that producers can come back
# later in the day; short enough that disk doesn't fill with old MIDIs.
_TOKEN_TTL_SECONDS    = 60 * 60 * 24

# Variation descriptions per generator — used in the response payload so
# the frontend can label v1/v2/v3 without knowing generator internals.
_CHORD_VARIATION_DESCRIPTIONS = ["Tight voicing", "Spread voicing", "Extended voicing"]
_BASS_VARIATION_DESCRIPTIONS  = ["Genre-canonical", "Alternative", "Variation pattern"]


# ── Request / response shapes ──────────────────────────────────────────────

class AssetContext(BaseModel):
    """Stable subset of GenerationContext that frontend must supply on
    every /api/generate_asset call. Stateless — we don't keep analysis
    state on the server."""
    detected_genre:  str
    user_key:        str
    user_bpm:        int
    section:         str = "drop"
    variation_count: int = 3

    @field_validator("variation_count")
    @classmethod
    def _clamp_variations(cls, v: int) -> int:
        return max(1, min(10, v))


class GenerateAssetRequest(BaseModel):
    asset_type:   str            = Field(..., description="chord_reharmonizer | bass_line | melody_direction")
    asset_params: dict           = Field(default_factory=dict)
    context:      AssetContext


class VariationOutput(BaseModel):
    variation_index: int
    filename:        str
    download_url:    str
    size_bytes:      int
    description:     str


class GenerateAssetResponse(BaseModel):
    success:    bool
    asset_type: str
    # For MIDI assets:
    outputs:    Optional[list[VariationOutput]] = None
    # For melody_direction:
    direction:  Optional[dict]                  = None
    metadata:   dict


# ── Cache ──────────────────────────────────────────────────────────────────

@dataclass
class _CacheEntry:
    expires_at: float
    response:   dict


class _AssetCache:
    """In-process cache keyed by SHA1 of the canonicalized request body.
    Single-process FastAPI is the deployment target; this is plenty."""

    def __init__(self, ttl_seconds: int = _CACHE_TTL_SECONDS):
        self._store: dict[str, _CacheEntry] = {}
        self._ttl = ttl_seconds

    @staticmethod
    def request_key(req: GenerateAssetRequest) -> str:
        payload = json.dumps({
            "asset_type":   req.asset_type,
            "asset_params": req.asset_params,
            "context":      req.context.model_dump(),
        }, sort_keys=True, separators=(",", ":"))
        return hashlib.sha1(payload.encode("utf-8")).hexdigest()

    def get(self, key: str) -> Optional[dict]:
        entry = self._store.get(key)
        if entry is None:
            return None
        if time.time() >= entry.expires_at:
            del self._store[key]
            return None
        return entry.response

    def put(self, key: str, response: dict) -> None:
        self._store[key] = _CacheEntry(
            expires_at=time.time() + self._ttl, response=response,
        )

    def clear(self) -> None:
        self._store.clear()


# ── Download tokens ────────────────────────────────────────────────────────

@dataclass
class _TokenRecord:
    file_path:  Path
    expires_at: float
    filename:   str


class _DownloadTokenStore:
    """HMAC-signed tokens granting one-shot download access for a single
    artifact. Records are kept in process memory so we can also clean up
    the underlying files on expiry. Cleanup runs lazily on access."""

    def __init__(self, secret: Optional[str] = None,
                  ttl_seconds: int = _TOKEN_TTL_SECONDS):
        self._secret = (secret or os.environ.get("TRAX_ASSET_SECRET")
                          or secrets.token_hex(32)).encode("utf-8")
        self._records: dict[str, _TokenRecord] = {}
        self._ttl = ttl_seconds
        # Per-process temp dir for MIDI artifacts. Cleaned up at exit.
        self._tmpdir = Path(tempfile.mkdtemp(prefix="trax_assets_"))

    @property
    def tmpdir(self) -> Path:
        return self._tmpdir

    def issue(self, file_path: Path) -> tuple[str, _TokenRecord]:
        """Mint a token for `file_path`. Returns (token, record)."""
        token_id = secrets.token_urlsafe(16)
        sig = hmac.new(self._secret, token_id.encode("utf-8"),
                         hashlib.sha256).hexdigest()[:16]
        token = f"{token_id}.{sig}"
        record = _TokenRecord(
            file_path=Path(file_path),
            expires_at=time.time() + self._ttl,
            filename=Path(file_path).name,
        )
        self._records[token] = record
        return token, record

    def consume(self, token: str) -> _TokenRecord:
        """Look up `token`. Raises HTTPException(404) if missing,
        HTTPException(410) if expired, HTTPException(403) on signature
        mismatch. Cleans expired records as a side effect."""
        self._sweep_expired()
        if "." not in token:
            raise HTTPException(status_code=403, detail="Malformed download token")
        token_id, sig = token.rsplit(".", 1)
        expected_sig = hmac.new(self._secret, token_id.encode("utf-8"),
                                  hashlib.sha256).hexdigest()[:16]
        if not hmac.compare_digest(sig, expected_sig):
            raise HTTPException(status_code=403, detail="Invalid download token")
        record = self._records.get(token)
        if record is None:
            raise HTTPException(status_code=404, detail="Download token not found or already expired")
        if time.time() >= record.expires_at:
            self._records.pop(token, None)
            raise HTTPException(status_code=410, detail="Download token expired")
        if not record.file_path.exists():
            self._records.pop(token, None)
            raise HTTPException(status_code=404, detail="Asset file no longer on disk")
        return record

    def _sweep_expired(self) -> None:
        now = time.time()
        to_drop = [t for t, r in self._records.items() if now >= r.expires_at]
        for t in to_drop:
            r = self._records.pop(t)
            try:
                if r.file_path.exists():
                    r.file_path.unlink()
            except OSError:
                pass

    def shutdown(self) -> None:
        """Release all tracked files. Used by tests; main app keeps the
        per-process tmpdir for the process lifetime."""
        self._records.clear()
        try:
            shutil.rmtree(self._tmpdir, ignore_errors=True)
        except Exception:
            pass


# ── Module-level singletons (the FastAPI app shares these) ─────────────────

_ASSET_CACHE  = _AssetCache()
_TOKEN_STORE  = _DownloadTokenStore()


def reset_for_tests() -> None:
    """Tests call this between cases to start with a clean cache + tmpdir."""
    global _ASSET_CACHE, _TOKEN_STORE
    _TOKEN_STORE.shutdown()
    _ASSET_CACHE  = _AssetCache()
    _TOKEN_STORE  = _DownloadTokenStore()


# ── Asset generation dispatch ──────────────────────────────────────────────

def _build_generation_context(ctx: AssetContext, *,
                                target_role: str) -> GenerationContext:
    try:
        return GenerationContext(
            user_key=ctx.user_key,
            user_bpm=ctx.user_bpm,
            detected_genre=ctx.detected_genre,
            section=ctx.section,
            target_role=target_role,
            variation_count=ctx.variation_count,
            output_modes=[OutputMode.MIDI],
        )
    except (ValueError, TypeError) as e:
        raise HTTPException(status_code=400, detail=f"Invalid context: {e}")


def _build_chord_response(req: GenerateAssetRequest,
                            generation_time_ms: int) -> dict:
    target_chord = req.asset_params.get("target_chord")
    if not target_chord:
        raise HTTPException(
            status_code=400,
            detail="chord_reharmonizer requires asset_params.target_chord",
        )
    ctx = _build_generation_context(req.context, target_role="chord_reharmonizer")
    try:
        gen = ChordReharmonizer(load_nitonia=False)
    except Exception as e:
        logger.exception("ChordReharmonizer init failed")
        raise HTTPException(status_code=503,
                              detail=f"Knowledge base unavailable: {e}")
    try:
        result = gen.generate(ctx, target_chord=target_chord,
                                output_dir=_TOKEN_STORE.tmpdir)
    except ChordParseError as e:
        raise HTTPException(status_code=400, detail=f"Invalid target_chord: {e}")
    except Exception as e:
        logger.exception("ChordReharmonizer.generate failed")
        raise HTTPException(status_code=500,
                              detail=f"Generation failed: {type(e).__name__}")
    return _midi_response(req, result.get(OutputMode.MIDI, []),
                            descriptions=_CHORD_VARIATION_DESCRIPTIONS,
                            generation_time_ms=generation_time_ms,
                            kb_query=gen.kb)


def _build_bass_response(req: GenerateAssetRequest,
                           generation_time_ms: int) -> dict:
    ctx = _build_generation_context(req.context, target_role="bass_line")
    try:
        gen = BassGenerator(load_nitonia=False)
    except Exception as e:
        logger.exception("BassGenerator init failed")
        raise HTTPException(status_code=503,
                              detail=f"Knowledge base unavailable: {e}")

    kwargs: dict = {"output_dir": _TOKEN_STORE.tmpdir}
    if "style_hint" in req.asset_params:
        kwargs["style_hint"] = req.asset_params["style_hint"]
    if "root_progression" in req.asset_params:
        kwargs["root_progression"] = req.asset_params["root_progression"]
    try:
        result = gen.generate(ctx, **kwargs)
    except Exception as e:
        logger.exception("BassGenerator.generate failed")
        raise HTTPException(status_code=500,
                              detail=f"Generation failed: {type(e).__name__}")
    return _midi_response(req, result.get(OutputMode.MIDI, []),
                            descriptions=_BASS_VARIATION_DESCRIPTIONS,
                            generation_time_ms=generation_time_ms,
                            kb_query=gen.kb)


def _build_melody_response(req: GenerateAssetRequest,
                             generation_time_ms: int) -> dict:
    mode = req.asset_params.get("mode")
    if mode not in (MODE_NEW, MODE_REIMAGINE, MODE_VARIATION):
        raise HTTPException(
            status_code=400,
            detail=(f"melody_direction requires asset_params.mode "
                    f"in [{MODE_NEW}, {MODE_REIMAGINE}, {MODE_VARIATION}]"),
        )
    source_analysis = req.asset_params.get("source_melody_analysis")
    if mode in (MODE_VARIATION, MODE_REIMAGINE) and not source_analysis:
        raise HTTPException(
            status_code=400,
            detail=(f"{mode} mode requires asset_params.source_melody_analysis "
                    f"(precomputed MelodyAnalysis dict)"),
        )
    chord_progression = req.asset_params.get("chord_progression")
    length_bars       = int(req.asset_params.get("length_bars", 4))

    ctx = _build_generation_context(req.context, target_role="melody_direction")
    try:
        md = MelodyDirection()
        response = md.generate_direction(
            ctx, mode=mode,
            source_melody_analysis=source_analysis,
            chord_progression=chord_progression,
            length_bars=length_bars,
        )
    except MelodyDirectionError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.exception("MelodyDirection.generate_direction failed")
        raise HTTPException(status_code=500,
                              detail=f"Generation failed: {type(e).__name__}")

    return {
        "success":    True,
        "asset_type": ASSET_TYPE_MELODY,
        "direction":  response.to_dict(),
        "metadata": {
            "generation_time_ms":         generation_time_ms,
            "knowledge_base_genre":       req.context.detected_genre,
            "knowledge_base_low_sample":  False,
        },
    }


def _midi_response(req: GenerateAssetRequest,
                     paths: list,
                     *,
                     descriptions: list[str],
                     generation_time_ms: int,
                     kb_query) -> dict:
    outputs: list[dict] = []
    for i, path in enumerate(paths):
        p = Path(path)
        token, _ = _TOKEN_STORE.issue(p)
        outputs.append({
            "variation_index": i + 1,
            "filename":        p.name,
            "download_url":    f"/api/download_asset/{token}",
            "size_bytes":      p.stat().st_size if p.exists() else 0,
            "description":     descriptions[i] if i < len(descriptions) else f"Variation {i + 1}",
        })
    low_sample = bool(kb_query and kb_query.is_low_sample(req.context.detected_genre))
    return {
        "success":    True,
        "asset_type": req.asset_type,
        "outputs":    outputs,
        "metadata": {
            "generation_time_ms":         generation_time_ms,
            "knowledge_base_genre":       req.context.detected_genre,
            "knowledge_base_low_sample":  low_sample,
        },
    }


# ── Router ─────────────────────────────────────────────────────────────────

def build_router(auth_dependency=None) -> APIRouter:
    """Build a router with /api/generate_asset and /api/download_asset/{token}.

    auth_dependency: optional FastAPI dependency to enforce auth. Tests
    pass None to skip; main.py passes the existing _check_api_key callable.
    """
    deps: list = [Depends(auth_dependency)] if auth_dependency else []
    router = APIRouter(dependencies=deps)

    @router.post("/api/generate_asset", response_model=GenerateAssetResponse)
    async def generate_asset(req: GenerateAssetRequest) -> dict:
        if req.asset_type not in ALL_ASSET_TYPES:
            raise HTTPException(
                status_code=400,
                detail=f"Unknown asset_type {req.asset_type!r}. "
                       f"Expected one of {list(ALL_ASSET_TYPES)}",
            )

        cache_key = _AssetCache.request_key(req)
        cached = _ASSET_CACHE.get(cache_key)
        if cached:
            return cached

        t0 = time.time()
        if req.asset_type == ASSET_TYPE_CHORD:
            response = _build_chord_response(req, 0)
        elif req.asset_type == ASSET_TYPE_BASS:
            response = _build_bass_response(req, 0)
        else:
            response = _build_melody_response(req, 0)
        response["metadata"]["generation_time_ms"] = int((time.time() - t0) * 1000)

        _ASSET_CACHE.put(cache_key, response)
        return response

    @router.get("/api/download_asset/{token}")
    async def download_asset(token: str) -> FileResponse:
        record = _TOKEN_STORE.consume(token)
        return FileResponse(
            path=str(record.file_path),
            media_type="audio/midi",
            filename=record.filename,
            headers={
                "Content-Disposition": f'attachment; filename="{record.filename}"',
            },
        )

    return router
