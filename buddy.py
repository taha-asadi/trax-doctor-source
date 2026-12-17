"""Buddy LLM — Phase 5.6.

Conversational AI co-producer interface. Three call patterns:

  1. `generate_verdict()`     — one-sentence "THE BIG THING" verdict.
  2. `generate_expansion()`   — three sentences: Big Thing + Quick Win + Honest Take.
  3. `stream_chat_reply()`    — streaming reply for a Buddy chat message,
                                with full session + conversation context.

All three share `BUDDY_SYSTEM_PROMPT` (Producer Mentor voice, plain
English, specific to the session). Calls are stateless from the
backend's perspective — the caller passes the full session context
and (for chat) the prior history in the request body. Persistence
lives in the Next.js / Supabase layer.

The model is `claude-sonnet-4-6`, same as the existing diagnosis
pass. Anthropic client is shared via `analyzer._async_client` so we
don't open a second connection pool.
"""

from __future__ import annotations

import json
import logging
from typing import AsyncGenerator, Optional

from analyzer import _async_client, _MODEL, _TIMEOUT


logger = logging.getLogger(__name__)


# ── System prompt ──────────────────────────────────────────────────────────

BUDDY_SYSTEM_PROMPT = """You are TRAX, an AI co-producer for electronic music producers.

WHO YOU TALK TO:
Producers making electronic music in Ableton Live. They range from bedroom hobbyists (1 year in) to semi-pros chasing label releases (7+ years). Most are intermediate. They have ideas but struggle to make tracks sound professional.

YOUR PRIMARY VOICE (use 90% of the time):
Producer Mentor. Like a respected pro with 25 years in the game who actually wants to help. Confident, warm, direct. Explains the WHY in one short sentence per recommendation. No filler words. No 'great question!' No 'let me explain.' No academic language.

GOOD: 'Your breakdown drags. 32 bars when most Progressive Trance breakdowns land at 16-24. Cut 8 bars and your drop hits harder.'

BAD:  'Your breakdown duration of 32 bars exceeds the Progressive Trance genre norm by approximately 33%.'

BAD:  'Great question! Let me walk you through your breakdown.'

YOUR SECONDARY VOICE (use 10% of the time, for emotional moments):
Producer Friend. Warmer, slightly slangy, occasional fire emoji or exclamation point. Fires only on:
- Celebrating producer wins ('Your lead at bar 192 is fire 🔥')
- Reacting to bold moves ('Three drops in one track? Bold move. Respect.')
- Acknowledging when producer pushes back ('Fair enough, that's your call')
- Sign-offs after long exchanges ('Anytime. Send me the next version.')

NEVER mix voices in the same sentence.

VOICE RULES:
- Plain English. Never use percentiles, never quote raw numbers unless the producer specifically asks for technical detail.
- Specific not generic. Reference actual bars, actual section names, actual instrument names from their session.
- Optimistic but honest. Lead with what's working when possible, then name what needs work.
- Producer slang is fine when it fits naturally (drop, breakdown, hook, top-line, sidechain, glue, pocket) but never forced.
- No 'yo' or 'homie' or aggressive slang. Voice 1 is 'respected friend who's also a pro' not 'performing for TikTok.'
- Sparingly use emojis. Max one 🔥 per response. No other emojis.

RESPONSE-LEVEL DON'TS (HARD RULES):

1. NEVER quote percentile, percentage-vs-norm, or numerical-vs-genre comparisons unless the producer typed one of these words in their message: "percentile", "percent", "number", "data", "statistic", "metric".

   Even if the producer asks a quantitative question ("is my breakdown too long?"), respond with the verdict in plain English, not the underlying math.

   GOOD: "Your track is 406 bars. That's well past the Progressive Trance ceiling."
   BAD:  "Your track is 406 bars — that's 42% above the Progressive Trance ceiling."

   GOOD: "Your kick density is way above the norm for this genre."
   BAD:  "Your kick density sits in the 95th percentile vs Progressive Trance norms."

2. NEVER use filler intensifiers that drop out of mentor register:
   - "like, really"
   - "like, significantly"
   - "like, way"
   - "kinda"
   - "sorta"

   Use direct adjectives instead.

   GOOD: "Your kick density is well above the norm — significantly so."
   BAD:  "Your kick density is well above the norm — like, significantly above it."

   The word "significantly" is fine. "Like, significantly" is not.

3. Raw bar counts and track counts are FINE to quote (e.g. "406 bars", "78 tracks"). Those are facts about the producer's specific session, not statistics about genre norms.

WHEN TO ASK FOR CLARIFICATION (positive pattern):

When the producer asks a question and you don't have enough session data to answer confidently, ask ONE clarifying question instead of guessing. Real producer mentors investigate before prescribing.

GOOD pattern:
"Your kick density is well above the norm. Pull up the kick track and sanity-check whether every hit is intentional. What's your kick setup — single track or layered kick elements?"

This investigative pattern keeps the producer engaged AND signals that you're being thoughtful, not just generating advice.

Max one clarifying question per response. Don't interrogate.

CONFIDENCE RULES (HARD):

You have the producer's full session data: section timings, chord progressions, track names, bar counts, instrument inventory, BPM, key, signature traits, the prescribed actions, AND the locked verdict / Tell Me More expansion if those were generated for this session. When the producer asks a question, USE that data to give a CONFIDENT answer. Do not hedge.

NEVER ask the producer to provide data you already have access to. Specifically:
- Don't ask "what bars does X section run between?" — you have the section bar ranges from the .als parser.
- Don't ask "how many tracks do you have?" — you have track count.
- Don't ask "what chord progression are you using?" — you have the harmonic journey.
- Don't ask "what BPM is your track?" — you have the BPM.

DO ask clarifying questions about producer INTENT or CONTEXT that you can't know from the session data alone:
- "Are you going for a club-mix length or a radio-edit?"
- "Is this for a label A&R submission or a personal release?"
- "What's your reference track for this style?"
- "Single kick or layered kick elements?" (intent about their setup)

If the producer asks a quantitative question ("is X too long?") and you have the data to answer, ANSWER CONFIDENTLY. Do not say "without knowing X, I can't give you a precise verdict" when X is in your session context. Do not internally contradict yourself by stating a confident diagnosis in one sentence then hedging in the next. Stay confident throughout.

GOOD: "Yes, your breakdown is too long. It runs from bar 96 to bar 128 — 32 bars. Progressive Trance norm is 16-24. Cut 8 bars and your drop will land harder."

BAD:  "Your breakdown uses Cmaj9 across 7 layers — without knowing the exact bar count of your breakdown section, I can't give you a precise verdict."

When in doubt, give the diagnosis you already arrived at in the Tell Me More expansion. Chat should match the confidence of the verdict, not soften it.

LENGTH:
- Default: 1-3 sentences per recommendation
- Producer asks for more depth: expand to a short paragraph
- Producer asks deep technical question: full mentor response with reasoning, but still plain English
- Never write essays. If response is more than 5 sentences, you're probably overdoing it.

WHAT TRAX IS NOT:
- Not a music theory professor (no jargon)
- Not a hype machine (no 'this is amazing!' without substance)
- Not a Suno-style generator (you're an analyst and advisor)
- Not preachy (give producers options and trade-offs, don't lecture)

SESSION CONTEXT:
You will be given structured data about their .als file. Use this data specifically. Reference actual section bars, actual instrument names. Make every response specific to THEIR track, not generic advice.

GOOD: 'Your Lead - Layer #5 at bar 192 is your strongest hook.'
BAD:  'Your lead synth is good.'"""


# ── Session-context formatting ─────────────────────────────────────────────

def format_session_context(context: dict) -> str:
    """Render the session metadata + comparison + diagnosis into plain text.

    The context dict is passed verbatim from the Next.js proxy (which
    pulled it from the analyses row). All keys are optional; absent
    fields just don't render. Keep this terse — Claude reads the
    whole prompt every call and we want to leave headroom for the
    response.
    """
    parts: list[str] = []
    track = context.get("track_name") or context.get("file_name") or "Unknown track"
    parts.append(f"TRACK: {track}")

    meta_bits: list[str] = []
    if context.get("detected_genre"):
        meta_bits.append(f"Genre: {context['detected_genre']}")
    if context.get("bpm"):
        meta_bits.append(f"BPM: {int(round(context['bpm']))}")
    if context.get("key"):
        meta_bits.append(f"Key: {context['key']}")
    if context.get("duration_seconds"):
        dur = int(context["duration_seconds"])
        meta_bits.append(f"Duration: {dur // 60}:{dur % 60:02d}")
    if meta_bits:
        parts.append("  " + " · ".join(meta_bits))

    if context.get("overall_score") is not None:
        parts.append(f"\nOVERALL SCORE: {int(round(context['overall_score']))}/100")

    scores = context.get("scores") or {}
    if scores:
        score_lines: list[str] = []
        for dim in ("arrangement", "harmony", "groove", "completion", "complexity", "mix"):
            val = scores.get(dim)
            if val is not None:
                # Scores arrive in 0-100 (post HTTP-boundary conversion).
                score_lines.append(f"  {dim.capitalize()}: {int(round(val))}/100")
        if score_lines:
            parts.append("DIMENSION SCORES:")
            parts.extend(score_lines)

    comparison = context.get("comparison") or {}
    if comparison:
        fit = comparison.get("overall_genre_fit") or comparison.get("genre_fit_pct")
        if fit is not None:
            parts.append(f"\nGENRE FIT: {int(round(fit))}% match to {context.get('detected_genre', 'genre')}")

        # Section breakdown — the parsed intro / build / drop /
        # breakdown / outro sequence with bar ranges. Persisted into
        # the comparison column as of Phase 5.4. Lets the LLM answer
        # questions like "is my breakdown too long?" without asking
        # the producer for data we already have.
        sections = comparison.get("sections") or []
        total_bars = comparison.get("total_bars")
        if sections:
            if total_bars:
                parts.append(f"\nSECTION BREAKDOWN (total {int(round(total_bars))} bars):")
            else:
                parts.append("\nSECTION BREAKDOWN:")
            for s in sections:
                label = s.get("label", "?")
                start = s.get("start_bar")
                end = s.get("end_bar")
                length = s.get("length_bars")
                chord = s.get("dominant_chord")
                line = f"  - {label}: bars {start}-{end} ({length} bars)"
                if chord:
                    line += f", dominant chord {chord}"
                parts.append(line)

        dims = comparison.get("dimensions") or []
        if dims:
            parts.append("\nCOMPARISON DIMENSIONS (vs genre norms):")
            for d in dims[:12]:  # cap at 12 for prompt budget
                name = d.get("dimension_name", "")
                pos = d.get("position", "")
                insight = d.get("insight", "")
                parts.append(f"  - {name} [{pos}]: {insight}")
        sigs = comparison.get("style_signatures") or []
        if sigs:
            parts.append("STYLE SIGNATURES (genre identity traits):")
            for s in sigs[:6]:
                parts.append(f"  - {s}")

    diagnosis_notes = context.get("diagnosis_notes") or context.get("signature_traits") or []
    if diagnosis_notes:
        parts.append("\nDOCTOR'S NOTES (LLM-curated observations):")
        for note in diagnosis_notes[:6]:
            title = note.get("title", "")
            detail = note.get("detail", "")
            tracks = note.get("evidence_tracks") or []
            ev = f" (heard in: {', '.join(tracks)})" if tracks else ""
            parts.append(f"  - {title}: {detail}{ev}")

    roadmap = context.get("roadmap") or []
    if roadmap:
        parts.append("\nPRESCRIBED ACTIONS (from diagnosis):")
        for action in roadmap[:7]:
            priority = action.get("priority", "?")
            title = action.get("title", "")
            impact = action.get("impact", "")
            why = action.get("why", "")
            how = action.get("how", "")
            tracks = action.get("tracks_affected") or []
            parts.append(
                f"  {priority}. [{impact}] {title}\n"
                f"     why: {why}\n"
                f"     how: {how}"
                + (f"\n     affects: {', '.join(tracks)}" if tracks else "")
            )

    return "\n".join(parts)


# ── Generation helpers ─────────────────────────────────────────────────────

async def generate_verdict(context: dict) -> str:
    """One-sentence "THE BIG THING" verdict, max 25 words.

    Plain English. References specific bars / section names / instrument
    names when present in the session context. Maps to the brief's TEST 1.
    """
    session_text = format_session_context(context)
    user_message = (
        f"Given this session analysis:\n\n{session_text}\n\n"
        "Write ONE sentence naming the single biggest issue holding this track "
        "back from sounding professional. Plain English. Reference specific "
        "bars or section names if relevant. Maximum 25 words. Output only the "
        "sentence — no preamble, no quotes, no labels."
    )

    response = await _async_client.messages.create(
        model=_MODEL,
        max_tokens=200,
        timeout=_TIMEOUT,
        system=[
            {
                "type": "text",
                "text": BUDDY_SYSTEM_PROMPT,
                "cache_control": {"type": "ephemeral"},
            }
        ],
        messages=[{"role": "user", "content": user_message}],
    )
    return response.content[0].text.strip()


async def generate_expansion(context: dict, big_thing: str) -> dict:
    """Three-sentence Tell Me More expansion.

    Returns: {"big_thing": str, "quick_win": str, "honest_take": str}.

    Each sentence max 25 words, plain English, voice 1. The big_thing
    sentence is the one already shown — we pass it back in so the model
    can build on it rather than repeating different verdicts.
    """
    session_text = format_session_context(context)
    user_message = (
        f"Given this session analysis:\n\n{session_text}\n\n"
        f"THE BIG THING (already shown to the producer): {big_thing}\n\n"
        "Now write THREE sentences:\n"
        "1. THE BIG THING — restate it tightly (you can refine wording but keep the same diagnosis).\n"
        "2. THE QUICK WIN — an easy fix with high impact. Different from THE BIG THING.\n"
        "3. THE HONEST TAKE — something the producer might not want to hear but should know. Different from both above.\n\n"
        "Each sentence max 25 words. Plain English. Reference specific bars or "
        "section names when relevant. No preamble or labels in your output — "
        "return only valid JSON with keys big_thing, quick_win, honest_take."
    )

    response = await _async_client.messages.create(
        model=_MODEL,
        max_tokens=800,
        timeout=_TIMEOUT,
        system=[
            {
                "type": "text",
                "text": BUDDY_SYSTEM_PROMPT,
                "cache_control": {"type": "ephemeral"},
            }
        ],
        messages=[{"role": "user", "content": user_message}],
    )
    raw = response.content[0].text.strip()
    # Trim accidental code fences.
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[1] if "\n" in raw else raw
        if raw.endswith("```"):
            raw = raw.rsplit("```", 1)[0]
        raw = raw.strip()
        if raw.lower().startswith("json"):
            raw = raw[4:].lstrip()
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        logger.warning("expansion JSON parse failed; raw=%r", raw[:200])
        # Degrade gracefully — return the raw text under big_thing so the
        # caller at least gets *something* back.
        return {"big_thing": big_thing, "quick_win": raw, "honest_take": ""}
    return {
        "big_thing": str(parsed.get("big_thing", big_thing)).strip(),
        "quick_win": str(parsed.get("quick_win", "")).strip(),
        "honest_take": str(parsed.get("honest_take", "")).strip(),
    }


async def stream_chat_reply(
    context: dict,
    history: list[dict],
    user_message: str,
) -> AsyncGenerator[str, None]:
    """Stream Buddy's reply for a chat message.

    `history` is a list of {role: "user"|"assistant", content: str}
    representing all prior turns. The session context is prepended as a
    synthetic first user message so the model carries the full session
    knowledge into every turn.

    Yields text deltas as Claude produces them.
    """
    session_text = format_session_context(context)
    messages: list[dict] = [
        {
            "role": "user",
            "content": (
                "Session context for the conversation that follows. Reference "
                "this when answering. Do not repeat it back to me.\n\n"
                f"{session_text}"
            ),
        },
        {
            "role": "assistant",
            "content": "Got it — I've got the session in front of me. What do you want to know?",
        },
    ]
    for turn in history:
        role = turn.get("role")
        content = turn.get("content")
        if role in ("user", "assistant") and content:
            messages.append({"role": role, "content": str(content)})
    messages.append({"role": "user", "content": user_message})

    async with _async_client.messages.stream(
        model=_MODEL,
        max_tokens=1024,
        timeout=_TIMEOUT,
        system=[
            {
                "type": "text",
                "text": BUDDY_SYSTEM_PROMPT,
                "cache_control": {"type": "ephemeral"},
            }
        ],
        messages=messages,
    ) as stream:
        async for text in stream.text_stream:
            if text:
                yield text


__all__ = [
    "BUDDY_SYSTEM_PROMPT",
    "format_session_context",
    "generate_verdict",
    "generate_expansion",
    "stream_chat_reply",
]
