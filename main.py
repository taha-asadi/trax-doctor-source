from dotenv import load_dotenv
load_dotenv()

import json
import logging
import math
import os
import re
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.security import APIKeyHeader
from fastapi.staticfiles import StaticFiles
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from analysis.reference_comparison import ReferenceComparison
from analysis.user_patterns_builder import build_user_patterns
from analyzer import (
    analyze_master, analyze_mixdown, analyze_project,
    stream_master, stream_mixdown, stream_project_analysis,
)
from buddy import (
    generate_verdict as buddy_generate_verdict,
    generate_expansion as buddy_generate_expansion,
    stream_chat_reply as buddy_stream_chat_reply,
)
from assets_api import build_router as build_assets_router
from audio_analysis.audio_analyzer import AudioAnalyzer, AudioLoadError
from mastering.mastering_analysis import MasteringAnalysis
from mixing.mix_analysis import MixAnalysis
from audio_analyzer import AudioProfile, analyze_audio_file, detect_audio_mode
from genre_detector import detect_genre
from als_parser import parse_als
from scorer import dj_readiness_check, mix_readiness_score, score_project

# ── Logging ───────────────────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

# ── App setup ─────────────────────────────────────────────────────────────────

if not os.environ.get("ANTHROPIC_API_KEY"):
    logger.warning("ANTHROPIC_API_KEY not set — Claude API calls will fail")

app = FastAPI(title="TRAX Doctor", version="1.0.0")

# ── CORS ──────────────────────────────────────────────────────────────────────

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Rate limiting (10 req/hour per IP on analysis endpoints) ──────────────────

limiter = Limiter(key_func=get_remote_address, default_limits=[])
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# ── API Key auth ──────────────────────────────────────────────────────────────

_API_KEY_HEADER = APIKeyHeader(name="X-API-Key", auto_error=False)


def _check_api_key(
    request: Request,
    api_key: Optional[str] = Depends(_API_KEY_HEADER),
) -> None:
    expected = os.environ.get("TRAX_API_KEY")

    # No key configured — open access (dev mode)
    if not expected:
        return

    # Allow if X-API-Key header matches
    if api_key and api_key == expected:
        return

    # Derive server host from the request itself (works in both dev and prod)
    server_host = request.headers.get("host", "")
    origin      = request.headers.get("origin")  or ""
    referer     = request.headers.get("referer") or ""
    user_agent  = request.headers.get("user-agent") or ""

    # Allow localhost / loopback (developer machines)
    for val in (origin, referer):
        if val and ("localhost" in val or "127.0.0.1" in val):
            return

    # Allow same-origin: origin or referer contains the server's own host
    if server_host:
        for val in (origin, referer):
            if val and server_host in val:
                return

    # Allow browser EventSource / navigated GET requests.
    # Browsers omit Origin on EventSource and Referer may be suppressed by policy,
    # so if both are absent, there's no API key, and the UA is a browser, let it through.
    raw_origin  = request.headers.get("origin")
    raw_referer = request.headers.get("referer")
    if raw_origin is None and raw_referer is None and not api_key and "Mozilla" in user_agent:
        return

    raise HTTPException(
        status_code=403,
        detail="Invalid or missing API key. Set the X-API-Key header.",
    )


# ── Static files ──────────────────────────────────────────────────────────────

STATIC_DIR = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

# ── Reference comparison engine (Phase 2A.2) ─────────────────────────────────
# Single-instance, stateless. Reads KB JSON lazily and caches per (genre, file).
_REFERENCE_COMPARISON = ReferenceComparison()

# ── Audio analysis pipeline (Phase 2A.3) ─────────────────────────────────────
# Single-instance, stateless. librosa imports lazily on first call.
_AUDIO_ANALYZER = AudioAnalyzer()

# ── Mix analysis (Phase 2B) ──────────────────────────────────────────────────
# Stateless. Runs on top of AudioAnalyzer results for audio uploads.
_MIX_ANALYSIS = MixAnalysis()

# ── Mastering analysis (Phase 2C) ────────────────────────────────────────────
# Stateless. Runs after MixAnalysis when audio data is available.
_MASTERING_ANALYSIS = MasteringAnalysis()

# ── Asset generation endpoints (Phase 2A.1.5) ────────────────────────────────
# /api/generate_asset routes to chord/bass MIDI generators or melody direction.
# /api/download_asset/{token} serves generated MIDI artifacts.
app.include_router(build_assets_router(auth_dependency=_check_api_key))

AUDIO_EXTS = {"wav", "mp3"}

# ── NaN / Inf sanitisation ────────────────────────────────────────────────────

def _sanitize(obj):
    """Recursively replace non-finite floats with None so json.dumps stays valid."""
    if isinstance(obj, float):
        return None if (math.isnan(obj) or math.isinf(obj)) else obj
    if isinstance(obj, dict):
        return {k: _sanitize(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_sanitize(v) for v in obj]
    return obj


# ── <analysis> extraction ─────────────────────────────────────────────────────

# Matches <analysis>...</analysis> with optional surrounding markdown code fence.
# This is the single source of truth for strengths + actions emitted by Claude.
_ANALYSIS_RE = re.compile(
    r"(?:```\w*\s*\n?)?<analysis>\s*(.*?)\s*</analysis>(?:\s*\n?```)?",
    re.DOTALL | re.IGNORECASE,
)
_ANALYSIS_OPEN_RE = re.compile(r"(?:```\w*\s*\n?)?<analysis>", re.IGNORECASE)


def _extract_analysis(text: str) -> tuple[str, list[dict], list[dict]]:
    """Strip <analysis> block from diagnosis text; return (clean_text, actions, strengths).

    Replaces the previous _extract_action_plan. Handles complete blocks,
    code-fenced blocks, and responses truncated before the closing tag.
    """
    m = _ANALYSIS_RE.search(text)
    if m:
        raw_json = m.group(1).strip()
        clean = (text[: m.start()].rstrip() + "\n" + text[m.end() :]).strip()
        logger.debug("Found complete <analysis> block (%d chars)", len(raw_json))
    else:
        m_open = _ANALYSIS_OPEN_RE.search(text)
        if not m_open:
            logger.debug("No <analysis> tag found in %d-char response", len(text))
            return text, [], []
        raw_json = text[m_open.end():].strip()
        clean = text[: m_open.start()].strip()
        logger.debug("Truncated <analysis> (no closing tag), %d chars of JSON", len(raw_json))

    raw_json = re.sub(r"^```(?:json|xml)?\s*\n?", "", raw_json)
    raw_json = re.sub(r"\n?```\s*$", "", raw_json).strip()

    try:
        data = json.loads(raw_json)
        actions   = data.get("actions",   []) if isinstance(data.get("actions"),   list) else []
        strengths = data.get("strengths", []) if isinstance(data.get("strengths"), list) else []
        logger.debug("Parsed %d action(s), %d strength(s) from analysis", len(actions), len(strengths))
        return clean, actions, strengths
    except (json.JSONDecodeError, ValueError) as exc:
        logger.warning("Analysis JSON parse error: %s", exc)
        return clean, [], []


# ── Headline computation ──────────────────────────────────────────────────────

# Maps the constrained time_estimate enum from the prompt to minutes.
_TIME_EST_MINUTES: dict[str, int] = {
    "15 minutes": 15,
    "30 minutes": 30,
    "1 hour":     60,
    "2 hours":    120,
    "half day":   240,
}

# Inflation monitoring thresholds. We warn when the sum of projected_score_delta
# for critical+high actions exceeds max((9.5 - current) * RATIO, ABSOLUTE_FLOOR).
# The absolute floor prevents false positives at high current scores where the
# gap is small (e.g. current=8.7, gap=0.8 — a 1.4 sum would trip a pure ratio
# check even though 1.4 of legitimate score gain is plausible). Both tunable.
INFLATION_RATIO_THRESHOLD = 1.5
INFLATION_ABSOLUTE_FLOOR  = 1.5


def _format_hours_display(minutes_total: int) -> str:
    """Format the H value per all 8 edge cases in the spec.

    Returns one of:
      "under 1 hour"   — H rounds to <1 hour (cases 3, 8)
      "1 hour"         — exactly 1.0 hours (case 4, singular)
      "1.5 hours"      — half hours
      "3 hours"        — integer hours, .0 stripped (case 5)
      "12 hours"       — large H rendered verbatim, no cap (case 7)
    """
    if minutes_total < 60:
        return "under 1 hour"
    # Round to nearest 0.5 hour: divide minutes by 30 (=half-hours), round,
    # then divide by 2 to get hours. Banker's rounding on .5 boundaries is fine
    # since time_estimate enum values are all multiples of 15 min.
    half_hours = round(minutes_total / 30)
    h = half_hours / 2.0
    if h < 1.0:
        return "under 1 hour"
    if h == 1.0:
        return "1 hour"
    if h == int(h):
        return f"{int(h)} hours"
    return f"{h} hours"


def _compute_headline(current_score: float, actions: list[dict]) -> dict:
    """Compute the headline summary deterministically from action data.

    Backend-computed math always wins. Only critical+high actions count toward
    N (action count), projected score, and H (time estimate). Medium/low items
    still appear in the roadmap but are excluded from the headline.

    Returns a dict with the computed numbers AND the final assembled string,
    so the frontend never has to re-derive the format.
    """
    relevant = [a for a in actions if a.get("impact") in ("critical", "high")]
    n = len(relevant)
    current = round(float(current_score), 1)

    # Edge case 1: N=0 → no headline math, polish-only message
    if n == 0:
        return {
            "current_score":       current,
            "n_actions":           0,
            "projected_score":     current,
            "delta_sum":           0.0,
            "hours_estimate_min":  0,
            "hours_display":       "",
            "text": (f"Your track is at {current}/10. "
                     f"No critical issues detected. Polish recommendations below."),
            "audio_mode":          False,
        }

    # Sum projected_score_delta for critical+high actions only
    delta_sum = 0.0
    for a in relevant:
        d = a.get("projected_score_delta")
        if isinstance(d, (int, float)):
            delta_sum += float(d)

    # Edge case 2: cap projected at 9.5
    projected = round(min(9.5, current + delta_sum), 1)

    # Silent inflation monitoring (per Flag 4): log when delta sum implies
    # the model is inflating beyond the realistic 9.5 cap by >INFLATION_RATIO_THRESHOLD×.
    # Don't reject — production stays fast, monitoring catches the pattern.
    if current < 9.5:
        cap_threshold = max(
            (9.5 - current) * INFLATION_RATIO_THRESHOLD,
            INFLATION_ABSOLUTE_FLOOR,
        )
        if delta_sum > cap_threshold:
            logger.warning(
                "Projected score delta inflation detected: sum(deltas)=%.2f exceeds "
                "%.2f (= max((9.5 - %.1f) * %.1f, %.1f)). N=%d critical+high actions. "
                "Headline projected stays capped at %.1f.",
                delta_sum, cap_threshold, current, INFLATION_RATIO_THRESHOLD,
                INFLATION_ABSOLUTE_FLOOR, n, projected,
            )

    # Sum minutes for critical+high time estimates
    minutes_total = sum(
        _TIME_EST_MINUTES.get(a.get("time_estimate", ""), 0) for a in relevant
    )
    h_display = _format_hours_display(minutes_total)

    # Edge case 6: N=1 singular vs N≥2 plural
    if n == 1:
        text = (f"Your track is at {current}/10 right now. "
                f"1 change gets you to {projected}/10. "
                f"Estimated time to executable: {h_display}.")
    else:
        text = (f"Your track is at {current}/10 right now. "
                f"{n} changes get you to {projected}/10. "
                f"Estimated time to executable: {h_display}.")

    return {
        "current_score":      current,
        "n_actions":          n,
        "projected_score":    projected,
        "delta_sum":          round(delta_sum, 2),
        "hours_estimate_min": minutes_total,
        "hours_display":      h_display,
        "text":               text,
        "audio_mode":         False,
    }


def _audio_headline(audio_score: Optional[float], mode: str) -> dict:
    """Audio-mode headline fallback. Same shape as the project headline so the
    frontend never has to special-case based on mode — it gates on field
    contents, not field presence. A proper audio-mode headline (with projected
    scores tied to specific mix/master fixes) is a future phase.
    """
    if audio_score is not None:
        cur = round(float(audio_score), 1)
        text = f"Your {mode} scores {cur}/10. See full breakdown below."
    else:
        cur = None
        text = ""
    return {
        "current_score":      cur,
        "n_actions":          None,
        "projected_score":    None,
        "delta_sum":          None,
        "hours_estimate_min": None,
        "hours_display":      None,
        "text":               text,
        "audio_mode":         True,
    }


# ── Helpers ───────────────────────────────────────────────────────────────────

def _sse(event: str, data: dict) -> str:
    # Phase 3 streaming diagnostics: log every SSE emission with a
    # rough payload size so we can correlate backend yields against
    # the Next.js proxy's per-chunk log and the browser console.
    # Remove or downgrade to DEBUG after the SSE pipeline is verified.
    frame = f"event: {event}\ndata: {json.dumps(_sanitize(data))}\n\n"
    logger.info(
        "[sse.emit] event=%s bytes=%d", event, len(frame),
    )
    return frame


def _scores_to_pct(scores) -> dict:
    """Convert ProjectScore from the internal 0-10 scale to 0-100 for
    API emission.

    The scorer + LLM prompts speak in 0-10 (compact, matches grading
    conventions in the prompt templates). Everything downstream of the
    HTTP boundary — Supabase columns, the dashboard, the verdict-band
    logic in DashboardHero — expects 0-100. This helper is the single
    place that conversion happens, so the contract is clear and one-way.

    `complexity_state` ("below"/"at"/"above") and `has_master_limiter`
    (bool) pass through unchanged.
    """
    return {
        "arrangement":         round(scores.arrangement * 10.0, 1),
        "harmony":             round(scores.harmony * 10.0, 1),
        "groove":              round(scores.groove * 10.0, 1),
        "completion":          round(scores.completion * 10.0, 1),
        "complexity":          round(scores.complexity_numeric * 10.0, 1),
        "complexity_state":    scores.complexity_state,
        "complexity_numeric":  round(scores.complexity_numeric * 10.0, 1),
        "mix":                 round(scores.mix * 10.0, 1),
        "has_master_limiter":  scores.has_master_limiter,
        "total":               round(scores.total * 10.0, 1),
    }


def _comparison_to_pct_dict(result, project_data=None) -> dict:
    """Same idea for ComparisonResult: `overall_genre_fit` arrives as
    a 0.0-1.0 proportion from the reference engine; flip it to 0-100
    here so the dashboard's ring + the analyses.genre_fit_pct column
    both speak in percent.

    Phase 5.4 addition: when `project_data` is provided, attach the
    parsed section breakdown (intro / build / drop / breakdown / outro
    with start/end bar numbers + dominant chord) under
    `out["sections"]`. The Next.js stream proxy persists this whole
    payload verbatim into the analyses.comparison column, so Buddy
    can read it without a new SSE event or migration. The LLM uses
    it to answer questions like "is my breakdown too long?" without
    asking the producer for data we already have.
    """
    out = result.to_dict()
    fit = out.get("overall_genre_fit")
    if isinstance(fit, (int, float)):
        out["overall_genre_fit"] = round(fit * 100.0, 1)

    if project_data is not None:
        sections = _extract_sections(project_data)
        if sections:
            out["sections"] = sections
        bars = getattr(project_data, "arrangement_length_bars", None)
        if isinstance(bars, (int, float)) and bars > 0:
            out["total_bars"] = round(float(bars), 1)
    return out


def _extract_sections(project_data) -> list[dict]:
    """Pull named sections (intro/build/drop/breakdown/outro) with bar
    ranges off the parsed ProjectData via its harmonic_journey. Returns
    an empty list if the journey wasn't computed (audio path) or the
    track has no usable section data.
    """
    journey = getattr(project_data, "harmonic_journey", None)
    if not journey or not isinstance(journey, dict):
        return []
    section_chords = journey.get("section_chords")
    if not isinstance(section_chords, list):
        return []
    out: list[dict] = []
    for sc in section_chords:
        if not isinstance(sc, dict):
            continue
        label = sc.get("label")
        start = sc.get("start_bar")
        end = sc.get("end_bar")
        if not label or start is None or end is None:
            continue
        entry: dict = {
            "label":        str(label),
            "start_bar":    round(float(start), 1),
            "end_bar":      round(float(end), 1),
            "length_bars":  round(float(end) - float(start), 1),
        }
        chord = sc.get("chord")
        if chord:
            entry["dominant_chord"] = str(chord)
        out.append(entry)
    return out


def _track_payload(project_data) -> list[dict]:
    return [
        {
            "name": t.name,
            "type": t.track_type,
            "category": t.category,
            "clips": t.clip_count,
            "notes": len(t.note_pitches),
            "muted": t.is_muted,
            "has_eq": t.has_eq,
            "has_compressor": t.has_compressor,
            "has_limiter": t.has_limiter,
            "plugins": t.plugin_names[:8],
            "pattern": {
                "bars": t.pattern.pattern_bars,
                "chord": t.pattern.implied_chord,
                "pitch_classes": t.pattern.pitch_classes,
                "grid": t.pattern.grid,
                "notes_per_bar": t.pattern.notes_per_bar,
                "syncopation": t.pattern.syncopation_score,
                "repetitions": t.pattern.total_repetitions,
                "in_key": t.pattern.in_key,
            } if t.pattern else None,
        }
        for t in project_data.tracks
    ]


_SSE_HEADERS = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}


# ── Health check ──────────────────────────────────────────────────────────────

@app.get("/health")
async def health():
    return {"status": "ok", "version": "1.0.0"}


# ── Frontend ──────────────────────────────────────────────────────────────────

@app.get("/")
async def root():
    return FileResponse(STATIC_DIR / "index.html")


# ── Analysis endpoints ────────────────────────────────────────────────────────

@app.post("/analyze")
@limiter.limit("200/hour")
async def analyze(
    request: Request,
    file: UploadFile = File(...),
    mode: str = Form("auto"),
    _: None = Depends(_check_api_key),
):
    filename = file.filename or ""
    ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""

    if ext not in {"als"} | AUDIO_EXTS:
        raise HTTPException(
            status_code=400,
            detail="Please upload an Ableton .als, .wav, or .mp3 file.",
        )

    content = await file.read()
    if len(content) > 100 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="File too large (max 100 MB).")

    if ext == "als":
        return await _handle_als(content, filename)
    # Audio uploads with mode=auto (the default) go through the Phase 2A.3
    # project-from-audio pipeline: tempo + key + structure + harmonic +
    # spectral + loudness, then scoring/comparison/roadmap-equivalent.
    # mode=master / mode=mixdown still route to the legacy mastering-check
    # path for finished-track loudness/spectral analysis.
    if mode in ("master", "mixdown"):
        return await _handle_audio(content, filename, mode)
    return await _handle_audio_project(content, filename)


async def _handle_als(content: bytes, filename: str) -> JSONResponse:
    try:
        project_data = parse_als(content)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Failed to parse .als file: {exc}")

    # Genre must be detected first so score_project can use genre-aware bands
    # (Phase 1B: duration band for Arrangement, track-count band for Complexity).
    genre     = detect_genre(project_data)
    scores    = score_project(project_data, genre.detected)
    mix_ready = mix_readiness_score(project_data)
    dj_ready  = dj_readiness_check(project_data)

    # Reference comparison (Phase 2A.2): compare user's measured patterns to
    # the 19-genre KB norms. Result attaches to the API response AND gets
    # summarized into the LLM input so roadmap actions can cite specific
    # findings ("your bass syncopation is 0.42 — genre norm 0.55–0.85").
    try:
        user_patterns = build_user_patterns(
            project_data, harmonic_journey=project_data.harmonic_journey,
        )
        comparison_result = _REFERENCE_COMPARISON.compare(user_patterns, genre.detected)
    except Exception as exc:
        # Comparison is enhancement, not core — never block analysis on a
        # comparison failure. Log and continue with no comparison data.
        logger.exception("ReferenceComparison failed; continuing without it")
        comparison_result = None

    try:
        raw_diagnosis = await analyze_project(
            project_data, scores, genre.detected, genre.subgenre or "",
            comparison=comparison_result,
        )
    except TimeoutError:
        raise HTTPException(status_code=504, detail="Claude API timed out. Please try again.")
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Claude API error: {exc}")

    diagnosis, action_plan, strengths = _extract_analysis(raw_diagnosis)
    headline = _compute_headline(scores.total, action_plan)

    return JSONResponse(_sanitize({
        "mode": "project",
        "filename": filename,
        "headline":  headline,
        "strengths": strengths,
        "stats": {
            "bpm": project_data.bpm,
            "key": f"{project_data.estimated_key} {project_data.estimated_scale}",
            "time_signature": f"{project_data.time_signature_numerator}/{project_data.time_signature_denominator}",
            "arrangement_bars": project_data.arrangement_length_bars,
            "total_tracks": len(project_data.tracks),
            "total_clips": project_data.total_clips,
            "midi_notes": len(project_data.raw_note_pool),
            "ableton_version": project_data.ableton_version,
        },
        "tracks": _track_payload(project_data),
        # Scores converted from internal 0-10 → API 0-100 via _scores_to_pct.
        # The Lange 7.0 total now emits as 70.0 so the dashboard verdict
        # bands evaluate against the right scale.
        "scores": _scores_to_pct(scores),
        "diagnosis": diagnosis,
        "action_plan": action_plan,
        "genre": {
            "detected": genre.detected,
            "subgenre": genre.subgenre,
            "subgenre_description": genre.subgenre_description,
            "benchmark_source": genre.benchmark_source,
            "ambiguous": genre.ambiguous,
            "low_confidence": genre.low_confidence,
            "top": [
                {
                    "genre": m.genre,
                    "confidence_pct": m.confidence_pct,
                    "signals": m.signals,
                }
                for m in genre.top
            ],
        },
        "mix_readiness": {
            "score": mix_ready.score,
            "grade": mix_ready.grade,
            "color": mix_ready.color,
            "criteria": [
                {"name": c.name, "points": c.points, "max": c.max_points, "detail": c.detail}
                for c in mix_ready.criteria
            ],
        },
        "dj_readiness": {
            "pass_count": dj_ready.pass_count,
            "total": dj_ready.total,
            "badge": dj_ready.badge,
            "items": [
                {"name": it.name, "passed": it.passed, "detail": it.detail}
                for it in dj_ready.items
            ],
        },
        "emotional_arc":    project_data.emotional_arc,
        "tension_map":      {
            "segments":           project_data.tension_map.get("segments", []),
            "avg_tension":        project_data.tension_map.get("avg_tension", 0),
            "peak_tension_bar":   project_data.tension_map.get("peak_tension_bar", 0),
            "valley_tension_bar": project_data.tension_map.get("valley_tension_bar", 0),
            "dynamic_range":      project_data.tension_map.get("dynamic_range", 0),
        },
        # NOTE: sync_potential is deliberately NOT exposed. Backend keeps the
        # calculation in als_parser.assess_sync_potential for future use, but
        # the scoring needs validation against real sync placement data before
        # surfacing it to producers — generic scores damage credibility.
        "hook_assessments": {
            "hooks":          project_data.hook_assessments.get("hooks", [])[:6],
            "best_hook":      project_data.hook_assessments.get("best_hook"),
            "avg_hook_score": project_data.hook_assessments.get("avg_hook_score", 0),
            "hook_count":     project_data.hook_assessments.get("hook_count", 0),
            "layer_count":    project_data.hook_assessments.get("layer_count", 0),
        },
        "harmonic_journey": project_data.harmonic_journey,
        # Phase 2A.2: how the user's track compares to genre norms.
        # Wrap in _comparison_to_pct_dict so overall_genre_fit emits in
        # percent (0-100), not the 0.0-1.0 proportion the engine returns.
        "comparison":       _comparison_to_pct_dict(comparison_result, project_data) if comparison_result else None,
        # Phase 2A.3: marker indicating which pipeline served this response.
        "analysis_source":  "als",
        # Phase 2B: mix_report is only populated when audio samples are
        # available; the .als path doesn't currently attach audio, so we
        # emit null. Schema parity with the audio path is preserved.
        "mix_report":       None,
        # Phase 2C: mastering_report similarly requires audio data. Null
        # on the .als path until dual-upload support is added.
        "mastering_report": None,
    }))


async def _handle_audio_project(content: bytes, filename: str) -> JSONResponse:
    """Phase 2A.3 — audio-input full-project analysis.

    Returns the .als-style response shape with `analysis_source: 'audio'`.
    No LLM diagnosis or action_plan (audio doesn't carry the per-track
    MIDI data analyze_project() needs). Roadmap is empty; producers see
    the comparison engine's growth_opportunities as the primary feedback.
    """
    try:
        audio_result = _AUDIO_ANALYZER.analyze(content, filename_hint=filename)
    except AudioLoadError as exc:
        raise HTTPException(status_code=422,
                              detail=f"Failed to load audio: {exc}")
    except Exception as exc:
        logger.exception("Audio analysis failed")
        raise HTTPException(status_code=500,
                              detail=f"Audio analysis failed: {type(exc).__name__}")

    user_patterns  = audio_result.user_patterns
    audio_specific = audio_result.audio_specific
    metadata       = audio_result.metadata
    raw            = audio_result.raw

    # Genre detection from audio is harder than from .als (no track names
    # / plugin metadata). For v1 we default to 'edm_general' and let the
    # comparison engine produce useful output against that bucket.
    # Future: train a librosa-based genre classifier on the KB.
    detected_genre = "edm_general"

    # Comparison runs against user_patterns just like the .als path.
    try:
        comparison_result = _REFERENCE_COMPARISON.compare(user_patterns, detected_genre)
    except Exception:
        logger.exception("ReferenceComparison failed on audio path")
        comparison_result = None

    # Phase 2B mix analysis — runs on the loaded AudioFile so masking +
    # per-band stereo can use raw samples. Failures degrade silently
    # (mix_report = None) rather than blocking the analysis.
    try:
        mix_report = _MIX_ANALYSIS.analyze(
            audio_specific=audio_specific,
            user_patterns=user_patterns,
            genre=detected_genre,
            audio=audio_result.audio,
        )
    except Exception:
        logger.exception("MixAnalysis failed on audio path")
        mix_report = None

    # Phase 2C mastering analysis — runs on top of mix_report. Failures
    # degrade to mastering_report = None.
    mastering_report = None
    if mix_report is not None:
        try:
            mastering_report = _MASTERING_ANALYSIS.analyze(
                audio_specific=audio_specific,
                mix_report=mix_report.to_dict(),
                audio_metadata=metadata,
                genre=detected_genre,
            )
        except Exception:
            logger.exception("MasteringAnalysis failed on audio path")
            mastering_report = None

    # Compose a partial headline for the frontend's headline panel.
    bpm     = raw["tempo"]["bpm"]
    key     = raw["key"]["key"]
    mode    = raw["key"]["mode"]
    headline = {
        "verdict": (
            f"Audio analysis complete — detected {bpm:.0f} BPM, {key} {mode}. "
            f"Upload the .als for richer pattern-level analysis."
        ),
        "score_now":          None,
        "score_projected":    None,
        "headline_actions":   [],
        "remaining_minutes":  0,
    }

    return JSONResponse(_sanitize({
        "mode": "project",
        "filename": filename,
        "headline":  headline,
        "strengths": [],
        "stats": {
            "bpm":               bpm,
            "key":               f"{key} {mode}",
            "time_signature":    "4/4",
            "arrangement_bars":  user_patterns["structural"].get("total_bars", 0),
            "total_tracks":      None,
            "total_clips":       None,
            "midi_notes":        None,
            "ableton_version":   None,
        },
        "tracks":     [],
        "scores":     None,
        "diagnosis":  "",
        "action_plan": [],
        "genre": {
            "detected":           detected_genre,
            "subgenre":           "",
            "subgenre_description": "",
            "benchmark_source":   "audio_inferred",
            "ambiguous":          True,
            "low_confidence":     True,
            "top":                [],
        },
        "mix_readiness":  None,
        "dj_readiness":   None,
        "emotional_arc":  {},
        "tension_map":    {},
        "hook_assessments": {},
        "harmonic_journey": {},
        # overall_genre_fit converted to percent for API parity with the
        # .als path — see _comparison_to_pct_dict. Audio handler has
        # no ProjectData so we don't pass it; section breakdown stays
        # absent on the audio comparison payload (it isn't relevant
        # there anyway).
        "comparison":     _comparison_to_pct_dict(comparison_result) if comparison_result else None,
        # Phase 2A.3 — audio-specific sections + provenance marker.
        "analysis_source": "audio",
        "audio_specific":  audio_specific,
        "audio_metadata":  metadata,
        "audio_raw":       raw,
        # Phase 2B — mix analysis report (frequency / dynamics / stereo /
        # headroom / masking + actionable items).
        "mix_report":      mix_report.to_dict() if mix_report else None,
        # Phase 2C — mastering analysis report (streaming compatibility /
        # tonal balance / character / delivery / checklist).
        "mastering_report": mastering_report.to_dict() if mastering_report else None,
    }))


async def _handle_audio(content: bytes, filename: str, user_mode: str = "auto") -> JSONResponse:
    try:
        profile = analyze_audio_file(content, filename)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Audio analysis failed: {exc}")

    auto_detected = user_mode == "auto"
    final_mode = detect_audio_mode(profile) if auto_detected else user_mode

    try:
        if final_mode == "master":
            diagnosis = await analyze_master(profile)
        else:
            diagnosis = await analyze_mixdown(profile)
    except TimeoutError:
        raise HTTPException(status_code=504, detail="Claude API timed out. Please try again.")
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Claude API error: {exc}")

    dur_m = int(profile.duration_seconds // 60)
    dur_s = int(profile.duration_seconds % 60)

    payload: dict = {
        "mode": final_mode,
        "auto_detected": auto_detected,
        "filename": filename,
        "profile": {
            "format": profile.format,
            "duration_display": f"{dur_m}:{str(dur_s).zfill(2)}",
            "duration_seconds": profile.duration_seconds,
            "sample_rate": profile.sample_rate,
            "channels": profile.channels,
            "bit_depth": profile.bit_depth,
            "rms_dbfs": profile.rms_dbfs,
            "peak_dbfs": profile.peak_dbfs,
            "low_energy_pct": profile.low_energy_pct,
            "mid_energy_pct": profile.mid_energy_pct,
            "high_energy_pct": profile.high_energy_pct,
            "bass_heaviness": profile.bass_heaviness,
            "stereo_width": profile.stereo_width,
            "integrated_lufs":     profile.integrated_lufs,
            "true_peak_dbtp":      profile.true_peak_dbtp,
            "phase_correlation":   profile.phase_correlation,
            "dynamic_range_lu":    profile.dynamic_range_lu,
            "short_term_lufs_min": profile.short_term_lufs_min,
            "short_term_lufs_max": profile.short_term_lufs_max,
        },
        "diagnosis": diagnosis,
    }

    if final_mode == "master":
        payload["master_scores"] = _score_master(profile)

    # Audio-mode headline fallback (always-same-shape contract).
    # Master mode gets a real score from the 4 master-score dimensions averaged;
    # mixdown mode currently has no backend score so headline.current_score is None.
    audio_score: Optional[float] = None
    if final_mode == "master" and "master_scores" in payload:
        ms = payload["master_scores"]
        vals = [v for v in (ms.get("loudness"), ms.get("tonal"),
                            ms.get("dynamics"), ms.get("stereo"))
                if isinstance(v, (int, float))]
        if vals:
            audio_score = sum(vals) / len(vals)
    payload["headline"] = _audio_headline(audio_score, final_mode)
    payload["strengths"] = []  # not yet generated for audio mode

    return JSONResponse(_sanitize(payload))


def _score_master(profile: AudioProfile) -> dict:
    """0–10 scores: Loudness (LUFS), Tonal Balance, Dynamic Range (LU), Stereo Safety.

    Uses LUFS / dBTP / phase correlation / dynamic_range_lu where available,
    falling back to RMS/peak/width when LUFS is NaN (mp3 mutagen-only path).
    """
    def _v(x, default):
        return default if isinstance(x, float) and math.isnan(x) else x

    lufs  = _v(profile.integrated_lufs, float("nan"))
    tp    = _v(profile.true_peak_dbtp,  float("nan"))
    dr_lu = _v(profile.dynamic_range_lu, float("nan"))
    phase = _v(profile.phase_correlation, float("nan"))
    rms   = _v(profile.rms_dbfs,       -20.0)
    peak  = _v(profile.peak_dbfs,       -6.0)
    low   = _v(profile.low_energy_pct,  33.3)
    mid   = _v(profile.mid_energy_pct,  33.3)
    high  = _v(profile.high_energy_pct, 33.3)
    width = _v(profile.stereo_width,    0.25)

    # ── Loudness Compliance — LUFS-based, target −9 to −7 LUFS for competitive masters
    if not math.isnan(lufs):
        if -9.0 <= lufs <= -7.0:
            loudness = 10.0
        elif lufs > -7.0:
            # Over-loud — Spotify/Apple normalisation will turn it down hard
            loudness = max(0.0, 10.0 - (lufs + 7.0) * 3.5)
        elif lufs >= -11.0:
            loudness = max(6.0, 10.0 + (lufs + 9.0) * 1.0)
        elif lufs >= -14.0:
            loudness = max(4.0, 6.0 + (lufs + 11.0) * 0.7)
        else:
            loudness = max(0.0, 4.0 + (lufs + 14.0) * 0.3)
    else:
        # Legacy RMS fallback
        if -9.0 <= rms <= -6.0:        loudness = 10.0
        elif rms > -6.0:               loudness = max(0.0, 10.0 - (rms + 6.0) * 4.0)
        elif rms >= -12.0:             loudness = max(5.0, 10.0 + (rms + 9.0) * 0.8)
        elif rms >= -14.0:             loudness = max(3.0, 5.0 + (rms + 12.0) * 1.0)
        else:                          loudness = max(0.0, 3.0 + (rms + 14.0) * 0.3)

    # True-peak / inter-sample distortion penalty (HARD blocker if dBTP ≥ 0)
    if not math.isnan(tp):
        if tp >= 0.0:    loudness = min(loudness, 2.0)   # ISP clipping = distribution blocker
        elif tp > -0.3:  loudness = min(loudness, 6.0)   # Risky ceiling
    else:
        if peak >= 0.0:  loudness = min(loudness, 3.0)
        elif peak > -0.3: loudness = min(loudness, 6.0)

    # ── Dynamic Range (LU) — target 6–12 LU for mastered EDM
    if not math.isnan(dr_lu):
        if 6.0 <= dr_lu <= 12.0:    dynamics = 10.0
        elif dr_lu < 6.0:           dynamics = max(0.0, dr_lu / 6.0 * 10.0)
        else:                       dynamics = max(5.0, 10.0 - (dr_lu - 12.0) * 0.4)
    else:
        # Legacy crest-factor fallback
        crest = peak - rms
        if 6.0 <= crest <= 12.0:    dynamics = 10.0
        elif crest < 6.0:           dynamics = max(0.0, crest / 6.0 * 10.0)
        else:                       dynamics = max(5.0, 10.0 - (crest - 12.0) * 0.4)

    # ── Tonal Balance — Low 20–28%, Mid 48–55%, High 22–30%
    def _band(val, lo, hi, weight):
        if lo <= val <= hi:
            return weight
        excess = max(0.0, val - hi) + max(0.0, lo - val)
        return max(0.0, weight - excess * weight * 0.08)

    tonal = min(10.0, _band(low, 20, 28, 4.0) + _band(mid, 48, 55, 4.0) + _band(high, 22, 30, 2.0))

    # ── Stereo Safety: width + phase correlation (mono-compatibility)
    if 0.15 <= width <= 0.35:
        stereo = 10.0
    elif width < 0.10:
        stereo = max(3.0, 10.0 - (0.15 - width) * 50.0)
    elif width > 0.50:
        stereo = max(0.0, 10.0 - (width - 0.45) * 30.0)
    elif width > 0.45:
        stereo = max(5.0, 10.0 - (width - 0.45) * 20.0)
    else:
        stereo = 8.0
    # Phase correlation cap — < 0.3 is a club mono blocker, < 0 is phase cancellation
    if not math.isnan(phase):
        if phase < 0.0:    stereo = min(stereo, 2.0)
        elif phase < 0.3:  stereo = min(stereo, 5.0)
        elif phase < 0.5:  stereo = min(stereo, 8.0)

    return {
        "loudness": round(loudness, 1),
        "tonal":    round(tonal,    1),
        "dynamics": round(dynamics, 1),
        "stereo":   round(stereo,   1),
    }


# ── Streaming endpoint ────────────────────────────────────────────────────────

@app.post("/analyze-stream")
@limiter.limit("200/hour")
async def analyze_stream(
    request: Request,
    file: UploadFile = File(...),
    mode: str = Form("auto"),
    _: None = Depends(_check_api_key),
):
    filename = file.filename or ""
    ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""

    if ext not in {"als"} | AUDIO_EXTS:
        raise HTTPException(
            status_code=400,
            detail="Please upload an Ableton .als, .wav, or .mp3 file.",
        )

    content = await file.read()
    if len(content) > 100 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="File too large (max 100 MB).")

    if ext == "als":
        return StreamingResponse(
            _stream_als(content, filename), media_type="text/event-stream",
            headers=_SSE_HEADERS,
        )

    # Phase 3 (Next.js) drives mode='auto' for every audio upload; that
    # routes to the modern audio-project pipeline (Phase 2A.3) which
    # gathers comparison + mix_report + master_report and emits them as
    # discrete SSE events. The legacy master/mixdown streamer is kept
    # behind explicit mode kwargs for any direct API consumers that
    # still rely on the older shape.
    if mode == "auto":
        return StreamingResponse(
            _stream_audio_project(content, filename),
            media_type="text/event-stream",
            headers=_SSE_HEADERS,
        )

    return StreamingResponse(
        _stream_audio(content, filename, mode), media_type="text/event-stream",
        headers=_SSE_HEADERS,
    )


async def _stream_als(content: bytes, filename: str):
    yield _sse("status", {"step": "parse", "label": "Parsing project…"})

    try:
        project_data = parse_als(content)
    except Exception as exc:
        yield _sse("error", {"detail": f"Failed to parse .als file: {exc}"}); return

    yield _sse("status", {"step": "score", "label": "Computing scores…"})

    try:
        # Detect genre first — score_project uses genre-aware bands per Phase 1B.
        genre     = detect_genre(project_data)
        scores    = score_project(project_data, genre.detected)
        mix_ready = mix_readiness_score(project_data)
        dj_ready  = dj_readiness_check(project_data)
    except Exception as exc:
        yield _sse("error", {"detail": f"Scoring failed: {exc}"}); return

    yield _sse("stats", _sanitize({
        "filename": filename,
        "stats": {
            "bpm": project_data.bpm,
            "key": f"{project_data.estimated_key} {project_data.estimated_scale}",
            "time_signature": f"{project_data.time_signature_numerator}/{project_data.time_signature_denominator}",
            "arrangement_bars": project_data.arrangement_length_bars,
            "total_tracks": len(project_data.tracks),
            "total_clips": project_data.total_clips,
            "midi_notes": len(project_data.raw_note_pool),
            "ableton_version": project_data.ableton_version,
        },
        "tracks": _track_payload(project_data),
        # Scores converted 0-10 → 0-100 at the API boundary so the
        # dashboard verdict bands evaluate correctly. See _scores_to_pct.
        "scores": _scores_to_pct(scores),
        "genre": {
            "detected": genre.detected,
            "subgenre": genre.subgenre,
            "subgenre_description": genre.subgenre_description,
            "benchmark_source": genre.benchmark_source,
            "ambiguous": genre.ambiguous,
            "low_confidence": genre.low_confidence,
            "top": [
                {"genre": m.genre, "confidence_pct": m.confidence_pct, "signals": m.signals}
                for m in genre.top
            ],
        },
        "mix_readiness": {
            "score": mix_ready.score,
            "grade": mix_ready.grade,
            "color": mix_ready.color,
            "criteria": [
                {"name": c.name, "points": c.points, "max": c.max_points, "detail": c.detail}
                for c in mix_ready.criteria
            ],
        },
        "dj_readiness": {
            "pass_count": dj_ready.pass_count,
            "total": dj_ready.total,
            "badge": dj_ready.badge,
            "items": [
                {"name": it.name, "passed": it.passed, "detail": it.detail}
                for it in dj_ready.items
            ],
        },
        "emotional_arc":     project_data.emotional_arc,
        "tension_map":       {
            "segments":           project_data.tension_map.get("segments", []),
            "avg_tension":        project_data.tension_map.get("avg_tension", 0),
            "peak_tension_bar":   project_data.tension_map.get("peak_tension_bar", 0),
            "valley_tension_bar": project_data.tension_map.get("valley_tension_bar", 0),
            "dynamic_range":      project_data.tension_map.get("dynamic_range", 0),
        },
        # NOTE: sync_potential intentionally not surfaced — see _handle_als above.
        "hook_assessments":  {
            "hooks":          project_data.hook_assessments.get("hooks", [])[:6],
            "best_hook":      project_data.hook_assessments.get("best_hook"),
            "avg_hook_score": project_data.hook_assessments.get("avg_hook_score", 0),
            "hook_count":     project_data.hook_assessments.get("hook_count", 0),
            "layer_count":    project_data.hook_assessments.get("layer_count", 0),
        },
        "harmonic_journey":  project_data.harmonic_journey,
    }))

    # ── Phase 2A.2: reference comparison ───────────────────────────────
    # Computed BEFORE the LLM stage so the diagnosis can be genre-aware
    # (comparison_result is threaded into stream_project_analysis below).
    # The .als path doesn't carry audio bytes, so mix_report / master_report
    # remain null — sync /analyze sets them null here too. Mirror that.
    yield _sse("status", {"step": "comparison",
                          "label": "Comparing against 19-genre knowledge base…"})
    comparison_result = None
    try:
        user_patterns     = build_user_patterns(
            project_data, harmonic_journey=project_data.harmonic_journey,
        )
        comparison_result = _REFERENCE_COMPARISON.compare(
            user_patterns, genre.detected,
        )
    except Exception:
        # Comparison is enhancement, not core — never block the stream on
        # a comparison failure. Log and continue without it.
        logger.exception("ReferenceComparison failed in streaming path")
        comparison_result = None

    if comparison_result is not None:
        # _comparison_to_pct_dict flips overall_genre_fit from the 0-1
        # proportion the engine returns to a 0-100 percent for the API.
        # Pass project_data so the persisted comparison payload also
        # carries the parsed section breakdown (intro/build/drop/
        # breakdown/outro with bar ranges) — Buddy reads this to
        # answer questions like "is my breakdown too long?" without
        # asking the producer for data we already have.
        yield _sse(
            "comparison",
            _sanitize(_comparison_to_pct_dict(comparison_result, project_data)),
        )

    yield _sse("status", {"step": "ai", "label": "Consulting the Doctor…"})

    chunks: list[str] = []
    try:
        async for chunk in stream_project_analysis(
            project_data, scores, genre.detected, genre.subgenre or "",
            comparison=comparison_result,
        ):
            chunks.append(chunk)
            yield _sse("diagnosis_chunk", {"chunk": chunk})
    except TimeoutError:
        yield _sse("error", {"detail": "Claude API timed out. Please try again."}); return
    except Exception as exc:
        yield _sse("error", {"detail": f"Claude API error: {exc}"}); return

    yield _sse("status", {"step": "roadmap", "label": "Building roadmap…"})
    full_text = "".join(chunks)
    diagnosis, action_plan, strengths = _extract_analysis(full_text)
    headline = _compute_headline(scores.total, action_plan)

    yield _sse("action_plan", {
        "diagnosis":  diagnosis,
        "action_plan": action_plan,
        "strengths":  strengths,
        "headline":   headline,
    })
    yield _sse("done", {"mode": "project",
                        "analysis_source": "als",
                        "filename": filename})


async def _stream_audio_project(content: bytes, filename: str):
    """Phase 2A.3 audio-input full-project analysis over SSE.

    Mirrors the synchronous ``_handle_audio_project`` pipeline:
      1. ``_AUDIO_ANALYZER.analyze`` (librosa-based) → emit audio_ready
      2. ``_REFERENCE_COMPARISON.compare`` → emit comparison
      3. ``_MIX_ANALYSIS.analyze`` (Phase 2B) → emit mix_report
      4. ``_MASTERING_ANALYSIS.analyze`` (Phase 2C) → emit master_report

    No LLM call — audio doesn't carry the per-track MIDI data the
    diagnosis prompt needs, so the synchronous path returns an empty
    action_plan and so does this. Producers see the comparison engine's
    growth_opportunities + the mix/master reports as the primary
    feedback.

    Each stage degrades silently to ``None`` on failure rather than
    aborting the stream — parity with the sync handler.
    """
    yield _sse("status", {"step": "parse", "label": "Analyzing audio…"})

    try:
        audio_result = _AUDIO_ANALYZER.analyze(content, filename_hint=filename)
    except AudioLoadError as exc:
        yield _sse("error", {"detail": f"Failed to load audio: {exc}"}); return
    except Exception as exc:
        logger.exception("Audio analysis failed in streaming path")
        yield _sse("error",
                   {"detail": f"Audio analysis failed: {type(exc).__name__}"})
        return

    user_patterns  = audio_result.user_patterns
    audio_specific = audio_result.audio_specific
    metadata       = audio_result.metadata
    raw            = audio_result.raw

    # Phase 2A.3 — no learned genre classifier yet, default to edm_general
    # so the comparison engine still produces useful output. Future work:
    # train a librosa-feature genre classifier on the KB.
    detected_genre = "edm_general"

    bpm  = raw["tempo"]["bpm"]
    key  = raw["key"]["key"]
    mode = raw["key"]["mode"]
    headline = {
        "verdict": (
            f"Audio analysis complete — detected {bpm:.0f} BPM, {key} {mode}. "
            f"Upload the .als for richer pattern-level analysis."
        ),
        "score_now":          None,
        "score_projected":    None,
        "headline_actions":   [],
        "remaining_minutes":  0,
    }

    # Front-loaded payload — covers stats / genre / headline / scores
    # (null on audio) so the dashboard can paint immediately.
    yield _sse("audio_ready", _sanitize({
        "filename": filename,
        "analysis_source": "audio",
        "headline": headline,
        "stats": {
            "bpm":               bpm,
            "key":               f"{key} {mode}",
            "time_signature":    "4/4",
            "arrangement_bars":  user_patterns["structural"].get("total_bars", 0),
            "total_tracks":      None,
            "total_clips":       None,
            "midi_notes":        None,
            "ableton_version":   None,
        },
        "scores":     None,
        "genre": {
            "detected":           detected_genre,
            "subgenre":           "",
            "subgenre_description": "",
            "benchmark_source":   "audio_inferred",
            "ambiguous":          True,
            "low_confidence":     True,
            "top":                [],
        },
        "audio_specific":  audio_specific,
        "audio_metadata":  metadata,
        "audio_raw":       raw,
    }))

    # ── Phase 2A.2: reference comparison ───────────────────────────────
    yield _sse("status", {"step": "comparison",
                          "label": "Comparing to genre signatures…"})
    comparison_result = None
    try:
        comparison_result = _REFERENCE_COMPARISON.compare(
            user_patterns, detected_genre,
        )
    except Exception:
        logger.exception("ReferenceComparison failed in audio streaming path")
        comparison_result = None

    if comparison_result is not None:
        # See _comparison_to_pct_dict above — emits overall_genre_fit
        # as 0-100 so the dashboard's ring renders correctly.
        yield _sse("comparison", _sanitize(_comparison_to_pct_dict(comparison_result)))

    # ── Phase 2B: mix analysis ─────────────────────────────────────────
    yield _sse("status", {"step": "mix",
                          "label": "Running mix analysis…"})
    mix_report = None
    try:
        mix_report = _MIX_ANALYSIS.analyze(
            audio_specific=audio_specific,
            user_patterns=user_patterns,
            genre=detected_genre,
            audio=audio_result.audio,
        )
    except Exception:
        logger.exception("MixAnalysis failed in audio streaming path")
        mix_report = None

    if mix_report is not None:
        yield _sse("mix_report", _sanitize(mix_report.to_dict()))

    # ── Phase 2C: mastering analysis (requires mix_report) ─────────────
    mastering_report = None
    if mix_report is not None:
        yield _sse("status", {"step": "master",
                              "label": "Running mastering analysis…"})
        try:
            mastering_report = _MASTERING_ANALYSIS.analyze(
                audio_specific=audio_specific,
                mix_report=mix_report.to_dict(),
                audio_metadata=metadata,
                genre=detected_genre,
            )
        except Exception:
            logger.exception("MasteringAnalysis failed in audio streaming path")
            mastering_report = None

        if mastering_report is not None:
            yield _sse("master_report",
                       _sanitize(mastering_report.to_dict()))

    # Empty action_plan for audio (same as sync). Surfacing it lets the
    # client treat ALS + audio responses identically downstream.
    yield _sse("action_plan", {
        "diagnosis":  "",
        "action_plan": [],
        "strengths":  [],
        "headline":   headline,
    })
    yield _sse("done", {"mode": "project",
                        "analysis_source": "audio",
                        "filename": filename})


async def _stream_audio(content: bytes, filename: str, user_mode: str):
    yield _sse("status", {"step": "parse", "label": "Analyzing audio…"})

    try:
        profile = analyze_audio_file(content, filename)
    except Exception as exc:
        yield _sse("error", {"detail": f"Audio analysis failed: {exc}"}); return

    auto_detected = user_mode == "auto"
    final_mode = detect_audio_mode(profile) if auto_detected else user_mode

    dur_m = int(profile.duration_seconds // 60)
    dur_s = int(profile.duration_seconds % 60)

    payload: dict = {
        "filename": filename,
        "mode": final_mode,
        "auto_detected": auto_detected,
        "profile": {
            "format": profile.format,
            "duration_display": f"{dur_m}:{str(dur_s).zfill(2)}",
            "duration_seconds": profile.duration_seconds,
            "sample_rate": profile.sample_rate,
            "channels": profile.channels,
            "bit_depth": profile.bit_depth,
            "rms_dbfs": profile.rms_dbfs,
            "peak_dbfs": profile.peak_dbfs,
            "low_energy_pct": profile.low_energy_pct,
            "mid_energy_pct": profile.mid_energy_pct,
            "high_energy_pct": profile.high_energy_pct,
            "bass_heaviness": profile.bass_heaviness,
            "stereo_width": profile.stereo_width,
            "integrated_lufs":     profile.integrated_lufs,
            "true_peak_dbtp":      profile.true_peak_dbtp,
            "phase_correlation":   profile.phase_correlation,
            "dynamic_range_lu":    profile.dynamic_range_lu,
            "short_term_lufs_min": profile.short_term_lufs_min,
            "short_term_lufs_max": profile.short_term_lufs_max,
        },
    }
    if final_mode == "master":
        payload["master_scores"] = _score_master(profile)

    # Audio-mode headline fallback (always-same-shape contract).
    audio_score: Optional[float] = None
    if final_mode == "master" and "master_scores" in payload:
        ms = payload["master_scores"]
        vals = [v for v in (ms.get("loudness"), ms.get("tonal"),
                            ms.get("dynamics"), ms.get("stereo"))
                if isinstance(v, (int, float))]
        if vals:
            audio_score = sum(vals) / len(vals)
    payload["headline"]  = _audio_headline(audio_score, final_mode)
    payload["strengths"] = []

    yield _sse("audio_ready", _sanitize(payload))
    yield _sse("status", {"step": "ai", "label": "Consulting the Doctor…"})

    chunks: list[str] = []
    try:
        streamer = stream_master(profile) if final_mode == "master" else stream_mixdown(profile)
        async for chunk in streamer:
            chunks.append(chunk)
            yield _sse("diagnosis_chunk", {"chunk": chunk})
    except TimeoutError:
        yield _sse("error", {"detail": "Claude API timed out. Please try again."}); return
    except Exception as exc:
        yield _sse("error", {"detail": f"Claude API error: {exc}"}); return

    full_text = "".join(chunks)
    yield _sse("action_plan", {
        "diagnosis":   full_text,
        "action_plan": [],
        "strengths":   [],
        "headline":    payload["headline"],   # surface the audio-mode headline alongside diagnosis
    })
    yield _sse("done", {"mode": final_mode, "filename": filename})


# ── Buddy LLM endpoints (Phase 5.6) ───────────────────────────────────────
#
# Three stateless endpoints powering the new conversational TRAX interface.
# Each one receives the full session context in the request body — the
# Next.js proxy is responsible for loading it from Supabase and persisting
# any returned values back. Backend stays stateless (no DB client here).


@app.post("/buddy/verdict")
async def buddy_verdict(request: Request, _: None = Depends(_check_api_key)):
    """One-sentence "THE BIG THING" verdict for a completed analysis.

    Body: {context: {...session data...}}
    Returns: {verdict: str}
    """
    body = await request.json()
    context = body.get("context") or {}
    if not isinstance(context, dict):
        raise HTTPException(status_code=400, detail="context must be an object")
    try:
        verdict = await buddy_generate_verdict(context)
    except Exception as exc:
        logger.exception("buddy verdict generation failed")
        raise HTTPException(status_code=502, detail=f"Claude API error: {exc}")
    return {"verdict": verdict}


@app.post("/buddy/expand")
async def buddy_expand(request: Request, _: None = Depends(_check_api_key)):
    """Tell Me More expansion: Big Thing + Quick Win + Honest Take.

    Body: {context: {...session data...}, big_thing: str}
    Returns: {big_thing: str, quick_win: str, honest_take: str}
    """
    body = await request.json()
    context = body.get("context") or {}
    big_thing = (body.get("big_thing") or "").strip()
    if not isinstance(context, dict):
        raise HTTPException(status_code=400, detail="context must be an object")
    if not big_thing:
        raise HTTPException(status_code=400, detail="big_thing is required")
    try:
        result = await buddy_generate_expansion(context, big_thing)
    except Exception as exc:
        logger.exception("buddy expand generation failed")
        raise HTTPException(status_code=502, detail=f"Claude API error: {exc}")
    return result


@app.post("/buddy/chat")
async def buddy_chat(request: Request, _: None = Depends(_check_api_key)):
    """Stream a Buddy chat reply.

    Body: {
        context: {...session data...},
        history: [{role, content}, ...],  # prior turns, oldest first
        message: str                       # new user message
    }

    Response: text/event-stream. Two event types:
      - event: chunk  data: {"text": "..."}
      - event: done   data: {}
      - event: error  data: {"detail": "..."}
    """
    body = await request.json()
    context = body.get("context") or {}
    history = body.get("history") or []
    message = (body.get("message") or "").strip()
    if not isinstance(context, dict):
        raise HTTPException(status_code=400, detail="context must be an object")
    if not isinstance(history, list):
        raise HTTPException(status_code=400, detail="history must be an array")
    if not message:
        raise HTTPException(status_code=400, detail="message is required")

    async def event_stream():
        try:
            async for delta in buddy_stream_chat_reply(context, history, message):
                yield _sse("chunk", {"text": delta})
        except Exception as exc:
            logger.exception("buddy chat stream failed")
            yield _sse("error", {"detail": f"Claude API error: {exc}"})
            return
        yield _sse("done", {})

    return StreamingResponse(event_stream(), media_type="text/event-stream")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
