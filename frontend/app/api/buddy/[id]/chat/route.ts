/**
 * POST /api/buddy/[id]/chat
 *
 * Streams a Buddy chat reply for the given analysis. Body:
 *   { message: string, history?: ChatMessage[] }
 *
 * If `history` is omitted, the route uses `chat_history` from the row.
 * On stream completion we append the user message and the assistant
 * reply to the persisted `chat_history` so refreshes and other
 * sessions can see the conversation.
 *
 * Response is text/event-stream with the same frame shape FastAPI
 * emits (event: chunk / event: done / event: error). The accumulated
 * assistant text is tee'd off into a local buffer for the post-stream
 * Supabase write.
 */

import { NextResponse, type NextRequest } from 'next/server';

import { createClient } from '@/lib/supabase/server';
import type { AnalysesRow } from '@/lib/supabase/types';

interface RouteContext {
  params: Promise<{ id: string }>;
}

/**
 * DELETE /api/buddy/[id]/chat — clear the persisted chat_history for
 * the row. Producer-controlled chat reset. Auth-gated to the row's
 * owner; same ownership check the POST flow uses.
 */
export async function DELETE(_request: NextRequest, ctx: RouteContext) {
  const { id } = await ctx.params;
  if (!/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(id)) {
    return NextResponse.json({ error: 'invalid_id' }, { status: 400 });
  }
  const supabase = await createClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();
  if (!user) return NextResponse.json({ error: 'unauthorized' }, { status: 401 });

  const { data: row } = await supabase
    .from('analyses')
    .select('id, user_id')
    .eq('id', id)
    .maybeSingle<Pick<AnalysesRow, 'id' | 'user_id'>>();
  if (!row) return NextResponse.json({ error: 'not_found' }, { status: 404 });
  if (row.user_id !== user.id) {
    return NextResponse.json({ error: 'forbidden' }, { status: 403 });
  }

  const { error } = await supabase
    .from('analyses')
    .update({ chat_history: [] as unknown as AnalysesRow['chat_history'] } as never)
    .eq('id', id);
  if (error) {
    return NextResponse.json({ error: 'db_error', detail: error.message }, { status: 500 });
  }
  return NextResponse.json({ ok: true });
}

interface ChatMessage {
  role: 'user' | 'assistant';
  content: string;
  created_at?: string;
}

type Slice = Pick<
  AnalysesRow,
  | 'id'
  | 'user_id'
  | 'status'
  | 'file_name'
  | 'track_name'
  | 'bpm'
  | 'key'
  | 'duration_seconds'
  | 'detected_genre'
  | 'scores'
  | 'overall_score'
  | 'comparison'
  | 'roadmap'
  | 'signature_traits'
  | 'verdict'
  | 'chat_history'
  | 'chat_messages_count'
>;

const SSE_HEADERS: HeadersInit = {
  'Content-Type': 'text/event-stream; charset=utf-8',
  'Cache-Control': 'no-cache, no-transform',
  Connection: 'keep-alive',
  'X-Accel-Buffering': 'no',
};

export async function POST(request: NextRequest, ctx: RouteContext) {
  const { id } = await ctx.params;

  if (!/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(id)) {
    return NextResponse.json({ error: 'invalid_id' }, { status: 400 });
  }

  let body: { message?: string; history?: ChatMessage[] };
  try {
    body = await request.json();
  } catch {
    return NextResponse.json({ error: 'invalid_body' }, { status: 400 });
  }
  const userMessage = (body.message ?? '').trim();
  if (!userMessage) {
    return NextResponse.json({ error: 'empty_message' }, { status: 400 });
  }

  const supabase = await createClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();
  if (!user) return NextResponse.json({ error: 'unauthorized' }, { status: 401 });

  const { data: row, error: rowError } = await supabase
    .from('analyses')
    .select(
      'id, user_id, status, file_name, track_name, bpm, key, duration_seconds, detected_genre, scores, overall_score, comparison, roadmap, signature_traits, verdict, chat_history, chat_messages_count',
    )
    .eq('id', id)
    .maybeSingle<Slice>();

  if (rowError) {
    return NextResponse.json({ error: 'db_error', detail: rowError.message }, { status: 500 });
  }
  if (!row) return NextResponse.json({ error: 'not_found' }, { status: 404 });
  if (row.user_id !== user.id) return NextResponse.json({ error: 'forbidden' }, { status: 403 });
  // Chat is allowed on processing rows — the LLM uses whatever
  // session data has been persisted so far (BPM, key, genre,
  // partial scores). Producers chatting during the wait is the
  // product experience. Only failed rows can't chat.
  if (row.status === 'failed') {
    return NextResponse.json(
      { error: 'failed', detail: 'Analysis failed — cannot chat about it.' },
      { status: 409 },
    );
  }

  // Phase 5.6.0 — per-analysis chat cap removed. TRAX is single-tier
  // free. chat_messages_count column is still incremented (analytics)
  // but no longer gates new sends. Capture the current value for the
  // post-stream persistence write below.
  const chatUsed = row.chat_messages_count ?? 0;

  const fastApiUrl = process.env.FASTAPI_URL;
  const apiKey = process.env.FASTAPI_INTERNAL_TOKEN;
  if (!fastApiUrl) {
    return NextResponse.json(
      { error: 'config', detail: 'FASTAPI_URL not set on the server.' },
      { status: 500 },
    );
  }

  // History resolution: caller's payload overrides the row (lets the
  // browser maintain optimistic state); fall back to the persisted
  // chat_history so multi-tab / refresh resumes work.
  const history: ChatMessage[] = (() => {
    if (Array.isArray(body.history)) {
      return body.history.filter(
        (m): m is ChatMessage =>
          !!m && (m.role === 'user' || m.role === 'assistant') && typeof m.content === 'string',
      );
    }
    const persisted = row.chat_history as unknown;
    if (Array.isArray(persisted)) {
      return persisted as ChatMessage[];
    }
    return [];
  })();

  // Phase 5.6.0 — single context shape (the full one). The earlier
  // basic-vs-full split was tier-gated; with the tear-down everyone
  // gets the rich session detail (comparison dimensions, signature
  // traits, roadmap actions, section bar ranges, instrument names)
  // so the LLM can answer with the same specificity for every user.
  const context = {
    track_name:        row.track_name ?? row.file_name,
    file_name:         row.file_name,
    detected_genre:    row.detected_genre,
    bpm:               row.bpm,
    key:               row.key,
    duration_seconds:  row.duration_seconds,
    overall_score:     row.overall_score,
    scores:            row.scores,
    comparison:        row.comparison,
    diagnosis_notes:   row.signature_traits,
    roadmap:           row.roadmap,
    verdict:           row.verdict,
  };

  const headers: Record<string, string> = { 'Content-Type': 'application/json' };
  if (apiKey) headers['X-API-Key'] = apiKey;

  let upstream: Response;
  try {
    upstream = await fetch(`${fastApiUrl.replace(/\/$/, '')}/buddy/chat`, {
      method: 'POST',
      headers,
      body: JSON.stringify({ context, history, message: userMessage }),
    });
  } catch (e) {
    const message = e instanceof Error ? e.message : String(e);
    return synthError(`Couldn't reach the chat backend: ${message}`);
  }

  if (!upstream.ok || !upstream.body) {
    const detail = await upstream.text().catch(() => '');
    return synthError(`Chat backend returned ${upstream.status}: ${detail.slice(0, 240)}`);
  }

  // Pipe upstream → client and tee the assistant text into a buffer for
  // the post-stream history append. The counter increment happens
  // inside the proxy stream when `done` fires — same place we append
  // to chat_history — so a failed stream doesn't burn a turn.
  const stream = makeProxyStream({
    analysisId: id,
    upstream: upstream.body,
    supabase,
    userMessage,
    history,
    chatMessagesCountBefore: chatUsed,
  });

  return new Response(stream, { headers: SSE_HEADERS });
}

interface ProxyArgs {
  analysisId: string;
  upstream: ReadableStream<Uint8Array>;
  supabase: Awaited<ReturnType<typeof createClient>>;
  userMessage: string;
  history: ChatMessage[];
  chatMessagesCountBefore: number;
}

function makeProxyStream({
  analysisId,
  upstream,
  supabase,
  userMessage,
  history,
  chatMessagesCountBefore,
}: ProxyArgs): ReadableStream<Uint8Array> {
  const encoder = new TextEncoder();
  const decoder = new TextDecoder();

  let assistantBuf = '';
  let buffer = '';
  let terminated: 'done' | 'error' | null = null;

  return new ReadableStream<Uint8Array>({
    async start(controller) {
      const reader = upstream.getReader();
      try {
        while (true) {
          const { value, done } = await reader.read();
          if (done) break;
          controller.enqueue(value);

          buffer += decoder.decode(value, { stream: true });
          let split: number;
          while ((split = buffer.indexOf('\n\n')) >= 0) {
            const frame = buffer.slice(0, split);
            buffer = buffer.slice(split + 2);
            const parsed = parseSseFrame(frame);
            if (!parsed) continue;
            if (parsed.event === 'chunk' && parsed.data) {
              try {
                const obj = JSON.parse(parsed.data) as { text?: string };
                if (typeof obj.text === 'string') assistantBuf += obj.text;
              } catch {
                /* malformed chunk frame — ignore */
              }
            } else if (parsed.event === 'done') {
              terminated = 'done';
            } else if (parsed.event === 'error') {
              terminated = 'error';
            }
          }
        }
      } catch (e) {
        const message = e instanceof Error ? e.message : String(e);
        controller.enqueue(
          encoder.encode(`event: error\ndata: ${JSON.stringify({ detail: message })}\n\n`),
        );
      } finally {
        // Persist the new turn pair on a clean `done`. We deliberately
        // don't write on `error` — those turns are lost from history
        // and the producer can retry without burning a turn against
        // the per-analysis cap. chat_messages_count also bumps here
        // for the same reason: completed turns count, failed ones don't.
        if (terminated === 'done' && assistantBuf.trim().length > 0) {
          const now = new Date().toISOString();
          const newHistory: ChatMessage[] = [
            ...history,
            { role: 'user', content: userMessage, created_at: now },
            { role: 'assistant', content: assistantBuf, created_at: now },
          ];
          await supabase
            .from('analyses')
            .update({
              chat_history: newHistory as unknown as AnalysesRow['chat_history'],
              chat_messages_count: chatMessagesCountBefore + 1,
            } as never)
            .eq('id', analysisId);
        }
        controller.close();
      }
    },
  });
}

function parseSseFrame(block: string): { event: string; data: string | null } | null {
  let event = 'message';
  let data: string | null = null;
  for (const line of block.split('\n')) {
    if (line.startsWith('event: ')) event = line.slice(7).trim();
    else if (line.startsWith('data: ')) data = (data ?? '') + line.slice(6);
  }
  if (data === null) return null;
  return { event, data };
}

function synthError(detail: string): Response {
  const encoder = new TextEncoder();
  const body = new ReadableStream<Uint8Array>({
    start(controller) {
      controller.enqueue(
        encoder.encode(`event: error\ndata: ${JSON.stringify({ detail })}\n\n`),
      );
      controller.close();
    },
  });
  return new Response(body, { headers: SSE_HEADERS });
}
