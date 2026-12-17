/**
 * POST /api/analyses/[id]/stream
 *
 * Server-side SSE proxy between the browser and FastAPI's
 * /analyze-stream endpoint.
 *
 * Why this lives in the BFF and not browser→FastAPI directly:
 *   - The X-API-Key for FastAPI is server-only; we must not ship it to
 *     the client.
 *   - We persist structured payloads to the analyses row as they arrive
 *     so the row reflects current progress even if the client
 *     disconnects (e.g., user navigates away mid-stream).
 *   - Ownership checks: only the row's owner can stream it.
 *
 * Flow:
 *   1. Authenticate; verify caller owns the row.
 *   2. Short-circuit if already complete/failed (re-emit a synthetic
 *      `done` so the client UI walks to the dashboard without
 *      reissuing the LLM).
 *   3. Download the upload from Supabase Storage.
 *   4. POST the bytes to FastAPI /analyze-stream with X-API-Key.
 *   5. Wrap the FastAPI response body in a TransformStream that:
 *        - parses SSE frames as they pass through
 *        - writes structured chunks to the analyses row
 *        - forwards the raw frame to the client unchanged
 *   6. On `done` event: status='complete', completed_at, return.
 *   7. On `error` event: status='failed', error_code, error_message.
 *
 * The same row can be re-streamed manually if it stalls in processing
 * — Phase 8 polish adds a janitor for stranded rows.
 */

import { NextResponse, type NextRequest } from 'next/server';

import type { SseEvent } from '@/lib/api/types';
import { createClient } from '@/lib/supabase/server';
import type { AnalysesRow } from '@/lib/supabase/types';

interface RouteContext {
  params: Promise<{ id: string }>;
}

type AnalysisStreamSlice = Pick<
  AnalysesRow,
  'id' | 'user_id' | 'status' | 'storage_path' | 'file_name' | 'file_type'
>;

type SupabaseServerClient = Awaited<ReturnType<typeof createClient>>;

const SSE_HEADERS: HeadersInit = {
  'Content-Type': 'text/event-stream; charset=utf-8',
  'Cache-Control': 'no-cache, no-transform',
  Connection: 'keep-alive',
  'X-Accel-Buffering': 'no',
};

export async function POST(_request: NextRequest, ctx: RouteContext) {
  const { id } = await ctx.params;

  if (!/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(id)) {
    return NextResponse.json({ error: 'invalid_id' }, { status: 400 });
  }

  const supabase = await createClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();
  if (!user) {
    // Most common cause: the request reached the route without a Supabase
    // session cookie. In dev that usually means you signed in on one port
    // (e.g. 3001) and the browser is now hitting a different port (3000)
    // where the cookie doesn't exist. Sign in again on the active port.
    console.warn(
      `[sse.proxy] ${id} no session — getUser() returned null. Cookie likely missing or stale.`,
    );
    return NextResponse.json({ error: 'unauthorized' }, { status: 401 });
  }

  const { data: row, error: rowError } = await supabase
    .from('analyses')
    .select('id, user_id, status, storage_path, file_name, file_type')
    .eq('id', id)
    .maybeSingle<AnalysisStreamSlice>();

  if (rowError) {
    return NextResponse.json({ error: 'db_error', detail: rowError.message }, { status: 500 });
  }
  if (!row) {
    return NextResponse.json({ error: 'not_found' }, { status: 404 });
  }
  // RLS already filters to the user's rows, but defense in depth.
  if (row.user_id !== user.id) {
    return NextResponse.json({ error: 'forbidden' }, { status: 403 });
  }

  // Already terminal — synthesise a one-shot stream so the client UI
  // can walk to the dashboard via the normal `done` codepath.
  if (row.status === 'complete') {
    return synthDoneResponse(row.file_type === 'als' ? 'als' : 'audio');
  }
  if (row.status === 'failed') {
    return synthErrorResponse('Analysis already failed. Try uploading again.');
  }

  // TODO(phase-8): stream-lock to prevent duplicate FastAPI calls when a
  // user refreshes /analyses/[id] mid-stream. Currently we restart the
  // upstream from scratch, which re-bills Anthropic. The fix is a
  // `stream_started_at` column + a reasonable "still in flight" window
  // (~5 min). Punted to Phase 8 polish.
  //
  // For now, emit a console.warn whenever a stream is requested while
  // the row is still processing — gives us visibility into how often
  // this happens in real usage before we invest in the lock.
  console.warn(
    `[sse.proxy] ${id} stream requested while row.status=processing — may be a reload causing duplicate FastAPI run`,
  );

  // Download the file from Supabase Storage. Service-role here would
  // bypass RLS but the user's own client can read their own folder.
  const download = await supabase.storage.from('uploads').download(row.storage_path);
  if (download.error || !download.data) {
    await markFailed(supabase, id, {
      code: 'upload_failed',
      stage: 'storage_download',
      message: download.error?.message ?? 'Failed to download upload',
    });
    return synthErrorResponse(
      `Couldn't fetch the upload from storage: ${download.error?.message ?? 'unknown error'}`,
    );
  }

  const fastApiUrl = process.env.FASTAPI_URL;
  const apiKey = process.env.FASTAPI_INTERNAL_TOKEN;
  if (!fastApiUrl) {
    await markFailed(supabase, id, {
      code: 'unknown',
      stage: 'config',
      message: 'FASTAPI_URL not set on the server.',
    });
    return synthErrorResponse('Server misconfigured: FASTAPI_URL missing.');
  }

  // Build the multipart body for FastAPI. The /analyze-stream endpoint
  // takes the same `file` + `mode` form fields as /analyze.
  const form = new FormData();
  form.append('file', download.data, row.file_name);
  form.append('mode', 'auto');

  const headers: Record<string, string> = {};
  if (apiKey) headers['X-API-Key'] = apiKey;

  let upstream: Response;
  try {
    upstream = await fetch(`${fastApiUrl.replace(/\/$/, '')}/analyze-stream`, {
      method: 'POST',
      headers,
      body: form,
      // No timeout — SSE chunks keep the connection alive. The 240s
      // Vercel maxDuration is the hard outer bound.
    });
  } catch (e) {
    const message = e instanceof Error ? e.message : String(e);
    await markFailed(supabase, id, {
      code: 'analysis_failed',
      stage: 'fastapi_connect',
      message,
    });
    return synthErrorResponse(`Couldn't reach the analysis backend: ${message}`);
  }

  if (!upstream.ok || !upstream.body) {
    const detail = await upstream.text().catch(() => '');
    await markFailed(supabase, id, {
      code: 'analysis_failed',
      stage: 'fastapi_status',
      message: `FastAPI returned ${upstream.status}: ${detail.slice(0, 240)}`,
    });
    return synthErrorResponse(
      `Backend rejected the stream (${upstream.status}). Try again in a minute.`,
    );
  }

  // ── Pipe upstream → client with side-effect persistence ────────────
  console.log(`[sse.proxy] ${id} opening upstream stream`);
  const stream = makeProxyStream({
    analysisId: id,
    upstream: upstream.body,
    supabase,
    analysisSource: row.file_type === 'als' ? 'als' : 'audio',
  });

  return new Response(stream, { headers: SSE_HEADERS });
}

interface ProxyArgs {
  analysisId: string;
  upstream: ReadableStream<Uint8Array>;
  supabase: SupabaseServerClient;
  analysisSource: 'als' | 'audio';
}

/**
 * Build the proxy stream. Reads SSE frames from upstream, parses each,
 * applies a side-effect (persist to Supabase) when the event has
 * structured payload we care about, then re-emits the raw frame to the
 * downstream client.
 *
 * SSE framing is dead simple: events are separated by `\n\n`, each
 * frame has lines of `event: <name>` and `data: <json>`. We split on
 * `\n\n` and parse each block; any partial frame at the end of a chunk
 * is held in `buffer` until the next chunk arrives.
 */
function makeProxyStream({
  analysisId,
  upstream,
  supabase,
  analysisSource,
}: ProxyArgs): ReadableStream<Uint8Array> {
  const encoder = new TextEncoder();
  const decoder = new TextDecoder();

  // Accumulators for the diagnosis text — we receive it in many small
  // `diagnosis_chunk` events but only persist the joined string on the
  // `action_plan` event (or on `done` as a safety net).
  let diagnosisChunks = '';
  let diagnosis = '';
  let actionPlan: unknown[] = [];

  // Buffer state for SSE frame parsing.
  let buffer = '';
  // Cached state we may need at done time.
  let lastStats: Record<string, unknown> | null = null;
  let lastComparison: Record<string, unknown> | null = null;
  let lastMixReport: Record<string, unknown> | null = null;
  let lastMasterReport: Record<string, unknown> | null = null;
  let terminated: 'done' | 'error' | null = null;

  return new ReadableStream<Uint8Array>({
    async start(controller) {
      const reader = upstream.getReader();
      try {
        while (true) {
          const { value, done } = await reader.read();
          if (done) break;
          // Forward the raw chunk to the client immediately so the UI
          // sees frames as soon as FastAPI emits them.
          controller.enqueue(value);

          // Phase 3 streaming diagnostics: log each upstream chunk +
          // each parsed frame so we can verify the proxy is forwarding
          // events without buffering. Remove after pipeline is verified.
          console.log(
            `[sse.proxy] ${analysisId} chunk in: ${value.byteLength} bytes`,
          );

          buffer += decoder.decode(value, { stream: true });
          let split: number;
          // Process complete frames (separated by blank line).
          while ((split = buffer.indexOf('\n\n')) >= 0) {
            const frame = buffer.slice(0, split);
            buffer = buffer.slice(split + 2);
            const parsed = parseSseFrame(frame);
            if (parsed) {
              console.log(
                `[sse.proxy] ${analysisId} frame: type=${parsed.type}`,
              );
            }
            if (!parsed) continue;
            const sideEffect = await onSseEvent(parsed, {
              supabase,
              analysisId,
              analysisSource,
              accum: {
                diagnosisChunks: (s) => {
                  diagnosisChunks += s;
                },
                setActionPlan: (d, a) => {
                  diagnosis = d;
                  actionPlan = a;
                },
                setStats: (s) => {
                  lastStats = s;
                },
                setComparison: (c) => {
                  lastComparison = c;
                },
                setMixReport: (m) => {
                  lastMixReport = m;
                },
                setMasterReport: (m) => {
                  lastMasterReport = m;
                },
              },
            });
            if (sideEffect === 'done') {
              terminated = 'done';
              await markComplete(supabase, analysisId, {
                analysisSource,
                stats: lastStats,
                diagnosis: diagnosis || diagnosisChunks,
                actionPlan,
                comparison: lastComparison,
                mixReport: lastMixReport,
                masterReport: lastMasterReport,
              });
            } else if (sideEffect === 'error') {
              terminated = 'error';
            }
          }
        }
      } catch (e) {
        const message = e instanceof Error ? e.message : String(e);
        // Forward an error event to the client so the UI can render
        // the failed-state card.
        controller.enqueue(
          encoder.encode(`event: error\ndata: ${JSON.stringify({ detail: message })}\n\n`),
        );
        if (terminated === null) {
          await markFailed(supabase, analysisId, {
            code: 'analysis_failed',
            stage: 'stream_pipe',
            message,
          });
        }
      } finally {
        // If the upstream closed without a terminal event we treat it
        // as a failed analysis. Common case: FastAPI process died.
        if (terminated === null) {
          await markFailed(supabase, analysisId, {
            code: 'analysis_failed',
            stage: 'stream_closed_early',
            message: 'Backend closed the stream without a terminal event.',
          });
          controller.enqueue(
            encoder.encode(
              `event: error\ndata: ${JSON.stringify({ detail: 'Stream ended unexpectedly.' })}\n\n`,
            ),
          );
        }
        controller.close();
      }
    },
  });
}

interface SideEffectArgs {
  supabase: SupabaseServerClient;
  analysisId: string;
  analysisSource: 'als' | 'audio';
  accum: {
    diagnosisChunks: (chunk: string) => void;
    setActionPlan: (diagnosis: string, actionPlan: unknown[]) => void;
    setStats: (stats: Record<string, unknown>) => void;
    setComparison: (cmp: Record<string, unknown>) => void;
    setMixReport: (mix: Record<string, unknown>) => void;
    setMasterReport: (master: Record<string, unknown>) => void;
  };
}

/**
 * Dispatch a parsed SSE event to its persistence path. Returns 'done'
 * / 'error' to signal a terminal frame so the caller can finalise the
 * row. Persisting structured payloads as they arrive means a client
 * disconnect mid-stream still leaves the row populated up to that
 * point.
 */
async function onSseEvent(
  event: SseEvent,
  args: SideEffectArgs,
): Promise<'done' | 'error' | null> {
  const { supabase, analysisId, accum } = args;

  switch (event.type) {
    case 'stats': {
      accum.setStats(event.payload as unknown as Record<string, unknown>);
      const bpm = event.payload.stats.bpm;
      const key = event.payload.stats.key;
      const total = event.payload.scores?.total;
      const detectedGenre = event.payload.genre?.detected ?? null;
      const update = {
        bpm: typeof bpm === 'number' ? bpm : null,
        key: key ?? null,
        detected_genre: detectedGenre,
        scores: event.payload.scores as unknown as AnalysesRow['scores'],
        overall_score: typeof total === 'number' ? Math.round(total) : null,
      };
      await supabase.from('analyses').update(update as never).eq('id', analysisId);
      return null;
    }
    case 'audio_ready': {
      accum.setStats(event.payload as unknown as Record<string, unknown>);
      const bpm = event.payload.stats.bpm;
      const key = event.payload.stats.key;
      const detectedGenre = event.payload.genre?.detected ?? null;
      const update = {
        bpm: typeof bpm === 'number' ? bpm : null,
        key: key ?? null,
        detected_genre: detectedGenre,
        // Audio path emits scores=null — preserve that.
        scores: null,
        overall_score: null,
      };
      await supabase.from('analyses').update(update as never).eq('id', analysisId);
      return null;
    }
    case 'diagnosis_chunk': {
      accum.diagnosisChunks(event.payload.chunk);
      // We DON'T write each chunk to Supabase — too chatty. Diagnosis
      // text lands in the row on `action_plan` (or done as fallback).
      return null;
    }
    case 'action_plan': {
      accum.setActionPlan(
        event.payload.diagnosis,
        event.payload.action_plan as unknown[],
      );
      const update = {
        roadmap: event.payload.action_plan as unknown as AnalysesRow['roadmap'],
      };
      await supabase.from('analyses').update(update as never).eq('id', analysisId);
      return null;
    }
    case 'comparison': {
      const payload = event.payload as unknown as Record<string, unknown>;
      accum.setComparison(payload);
      // Backend now emits `overall_genre_fit` (Phase 4 type tightening);
      // the legacy `genre_fit_pct` field is still accepted as a fallback
      // for older rows.
      const fitPct =
        (payload['overall_genre_fit'] as number | undefined) ??
        (payload['genre_fit_pct'] as number | undefined);
      const traits = payload['signature_traits'];
      const update = {
        comparison: payload as unknown as AnalysesRow['comparison'],
        genre_fit_pct: typeof fitPct === 'number' ? Math.round(fitPct) : null,
        signature_traits:
          (traits ?? null) as unknown as AnalysesRow['signature_traits'],
      };
      await supabase.from('analyses').update(update as never).eq('id', analysisId);
      return null;
    }
    case 'mix_report': {
      const payload = event.payload as unknown as Record<string, unknown>;
      accum.setMixReport(payload);
      const update = {
        mix_report: payload as unknown as AnalysesRow['mix_report'],
      };
      await supabase.from('analyses').update(update as never).eq('id', analysisId);
      return null;
    }
    case 'master_report': {
      const payload = event.payload as unknown as Record<string, unknown>;
      accum.setMasterReport(payload);
      const update = {
        master_report: payload as unknown as AnalysesRow['master_report'],
      };
      await supabase.from('analyses').update(update as never).eq('id', analysisId);
      return null;
    }
    case 'done':
      return 'done';
    case 'error': {
      await markFailed(supabase, analysisId, {
        code: 'analysis_failed',
        stage: 'fastapi_error_event',
        message: event.payload.detail,
      });
      return 'error';
    }
    case 'status':
      // Status events are display-only. No persistence; pass through.
      return null;
    default:
      return null;
  }
}

/** Parse a single SSE frame block (separated by blank line upstream). */
function parseSseFrame(block: string): SseEvent | null {
  let eventType = 'message';
  let dataLine: string | null = null;

  for (const line of block.split('\n')) {
    if (line.startsWith('event: ')) {
      eventType = line.slice(7).trim();
    } else if (line.startsWith('data: ')) {
      dataLine = (dataLine ?? '') + line.slice(6);
    }
  }

  if (dataLine === null) return null;
  let payload: unknown;
  try {
    payload = JSON.parse(dataLine);
  } catch {
    payload = dataLine;
  }
  return { type: eventType, payload } as SseEvent;
}

async function markComplete(
  supabase: SupabaseServerClient,
  id: string,
  // The accumulated state is intentionally unused for now — per-event
  // writes have already persisted everything. Phase 8 may use this to
  // write a final consistency check (compare snapshot vs row state).
  _ctx: {
    analysisSource: 'als' | 'audio';
    stats: Record<string, unknown> | null;
    diagnosis: string;
    actionPlan: unknown[];
    comparison: Record<string, unknown> | null;
    mixReport: Record<string, unknown> | null;
    masterReport: Record<string, unknown> | null;
  },
): Promise<void> {
  // Flip status + stamp completed_at.
  const update: Partial<AnalysesRow> = {
    status: 'complete',
    completed_at: new Date().toISOString(),
  };
  await supabase
    .from('analyses')
    .update(update as never)
    .eq('id', id);

  // Consume one quota slot. This is the ONLY place the counter bumps —
  // failed / abandoned / in-flight analyses don't cost the user a slot.
  // Pro users have an effectively-unbounded counter; we still increment
  // for usage analytics but no surface gates on it.
  await incrementMonthlyCounter(supabase, id);
}

/**
 * Bump `profiles.analyses_this_month` for the row's owner. Read-then-
 * write is acceptable here because each user only owns their own row
 * and back-to-back uploads from the same user serialise through the
 * UI's "uploading" stage. Multi-tab edge cases are tolerated: worst
 * case a parallel upload reads the same stale counter and we
 * undercount by one. The canonical gate is still server-side at
 * upload time, so the user can't sneak past the cap.
 */
async function incrementMonthlyCounter(
  supabase: SupabaseServerClient,
  analysisId: string,
): Promise<void> {
  // Find the row's user_id (RLS scopes to the calling user, so this
  // is just the caller's id by construction).
  const { data: row } = await supabase
    .from('analyses')
    .select('user_id')
    .eq('id', analysisId)
    .maybeSingle<{ user_id: string }>();
  if (!row) return;

  const { data: profile } = await supabase
    .from('profiles')
    .select('analyses_this_month, tier, subscription_status')
    .eq('id', row.user_id)
    .maybeSingle<{
      analyses_this_month: number | null;
      tier: string | null;
      subscription_status: string | null;
    }>();
  if (!profile) return;

  const next = (profile.analyses_this_month ?? 0) + 1;
  await supabase
    .from('profiles')
    .update({ analyses_this_month: next } as never)
    .eq('id', row.user_id);
}

async function markFailed(
  supabase: SupabaseServerClient,
  id: string,
  failure: { code: string; stage: string; message: string },
): Promise<void> {
  await supabase
    .from('analyses')
    .update({
      status: 'failed',
      failed_stage: failure.stage,
      error_code: failure.code,
      error_message: failure.message,
    } as Partial<AnalysesRow> as never)
    .eq('id', id);
}

/** Build a one-shot SSE response that emits a synthetic `done` event
 *  and closes. Used when the caller hits an already-complete row. */
function synthDoneResponse(analysisSource: 'als' | 'audio'): Response {
  const encoder = new TextEncoder();
  const body = new ReadableStream<Uint8Array>({
    start(controller) {
      controller.enqueue(
        encoder.encode(
          `event: done\ndata: ${JSON.stringify({ mode: 'project', analysis_source: analysisSource, replay: true })}\n\n`,
        ),
      );
      controller.close();
    },
  });
  return new Response(body, { headers: SSE_HEADERS });
}

/** Build a one-shot SSE response that emits a synthetic `error` event
 *  and closes. Used when the row is failed or we can't start the
 *  stream. */
function synthErrorResponse(detail: string): Response {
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
