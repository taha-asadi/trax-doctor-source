/**
 * POST /api/buddy/[id]/expand
 *
 * Returns the Tell Me More expansion: { big_thing, quick_win,
 * honest_take }. Cached on the row at `tell_me_more`, generated lazily
 * on first call. Requires the verdict to already exist (we pass it
 * back to Claude so the expansion can refine wording without
 * contradicting what the producer has already seen).
 */

import { NextResponse, type NextRequest } from 'next/server';

import { createClient } from '@/lib/supabase/server';
import type { AnalysesRow } from '@/lib/supabase/types';

interface RouteContext {
  params: Promise<{ id: string }>;
}

interface ExpansionPayload {
  big_thing: string;
  quick_win: string;
  honest_take: string;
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
  | 'tell_me_more'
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
      'id, user_id, status, file_name, track_name, bpm, key, duration_seconds, detected_genre, scores, overall_score, comparison, roadmap, signature_traits, verdict, tell_me_more',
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
      { error: 'not_ready', detail: 'Analysis must be complete first.' },
      { status: 409 },
    );
  }
  if (!row.verdict || row.verdict.trim().length === 0) {
    return NextResponse.json(
      { error: 'no_verdict', detail: 'Generate the verdict before the expansion.' },
      { status: 409 },
    );
  }

  // Cache hit.
  const cached = row.tell_me_more as ExpansionPayload | null;
  if (cached && cached.big_thing && cached.quick_win && cached.honest_take) {
    return NextResponse.json({ ...cached, cached: true });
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
    upstream = await fetch(`${fastApiUrl.replace(/\/$/, '')}/buddy/expand`, {
      method: 'POST',
      headers,
      body: JSON.stringify({ context, big_thing: row.verdict }),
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

  const body = (await upstream.json()) as ExpansionPayload;
  if (!body.big_thing || !body.quick_win || !body.honest_take) {
    return NextResponse.json({ error: 'empty_expansion', detail: 'Incomplete expansion payload.' }, { status: 502 });
  }

  await supabase
    .from('analyses')
    .update({ tell_me_more: body as unknown as AnalysesRow['tell_me_more'] } as never)
    .eq('id', id);

  return NextResponse.json({ ...body, cached: false });
}
