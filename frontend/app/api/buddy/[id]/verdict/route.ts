/**
 * POST /api/buddy/[id]/verdict
 *
 * Returns the one-sentence "THE BIG THING" verdict for an analysis. If
 * the row already has a cached `verdict`, that's returned directly. If
 * not, we build the session context from the row, POST to FastAPI's
 * /buddy/verdict, persist the generated verdict back to the row, and
 * return it.
 *
 * Caching the verdict means re-renders / hard-refreshes don't trigger
 * another LLM call. The endpoint is idempotent for completed rows.
 */

import { NextResponse, type NextRequest } from 'next/server';

import { createClient } from '@/lib/supabase/server';
import type { AnalysesRow } from '@/lib/supabase/types';

interface RouteContext {
  params: Promise<{ id: string }>;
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
>;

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
    return NextResponse.json({ error: 'unauthorized' }, { status: 401 });
  }

  const { data: row, error: rowError } = await supabase
    .from('analyses')
    .select(
      'id, user_id, status, file_name, track_name, bpm, key, duration_seconds, detected_genre, scores, overall_score, comparison, roadmap, signature_traits, verdict',
    )
    .eq('id', id)
    .maybeSingle<Slice>();

  if (rowError) {
    return NextResponse.json({ error: 'db_error', detail: rowError.message }, { status: 500 });
  }
  if (!row) return NextResponse.json({ error: 'not_found' }, { status: 404 });
  if (row.user_id !== user.id) return NextResponse.json({ error: 'forbidden' }, { status: 403 });
  if (row.status !== 'complete') {
    return NextResponse.json(
      { error: 'not_ready', detail: 'Analysis must be complete before a verdict can be generated.' },
      { status: 409 },
    );
  }

  // Cache hit — return without re-billing Anthropic.
  if (row.verdict && row.verdict.trim().length > 0) {
    return NextResponse.json({ verdict: row.verdict, cached: true });
  }

  const fastApiUrl = process.env.FASTAPI_URL;
  const apiKey = process.env.FASTAPI_INTERNAL_TOKEN;
  if (!fastApiUrl) {
    return NextResponse.json(
      { error: 'config', detail: 'FASTAPI_URL not set on the server.' },
      { status: 500 },
    );
  }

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
  };

  const headers: Record<string, string> = { 'Content-Type': 'application/json' };
  if (apiKey) headers['X-API-Key'] = apiKey;

  let upstream: Response;
  try {
    upstream = await fetch(`${fastApiUrl.replace(/\/$/, '')}/buddy/verdict`, {
      method: 'POST',
      headers,
      body: JSON.stringify({ context }),
    });
  } catch (e) {
    const message = e instanceof Error ? e.message : String(e);
    return NextResponse.json({ error: 'fastapi_connect', detail: message }, { status: 502 });
  }

  if (!upstream.ok) {
    const detail = await upstream.text().catch(() => '');
    return NextResponse.json(
      { error: 'fastapi_status', status: upstream.status, detail: detail.slice(0, 480) },
      { status: 502 },
    );
  }

  const body = (await upstream.json()) as { verdict?: string };
  const verdict = (body.verdict ?? '').trim();
  if (!verdict) {
    return NextResponse.json({ error: 'empty_verdict' }, { status: 502 });
  }

  // Persist so repeat requests skip the LLM.
  await supabase
    .from('analyses')
    .update({ verdict } as never)
    .eq('id', id);

  return NextResponse.json({ verdict, cached: false });
}
