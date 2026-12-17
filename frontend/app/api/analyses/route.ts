/**
 * POST /api/analyses
 *
 * Phase 3 SSE rework: this endpoint NO LONGER calls FastAPI. It just
 *   1. validates the session
 *   2. validates the upload metadata
 *   3. enforces the per-user quota
 *   4. inserts an analyses row with status='processing'
 *   5. returns {id, status: 'processing'} so the client can navigate
 *      to /processing/[id] which opens the streaming endpoint at
 *      POST /api/analyses/[id]/stream.
 *
 * Splitting the row creation from the stream lets the processing page
 * own the stream lifecycle, survive refreshes, and keep this endpoint
 * fast (no LLM wall time means no timeout pressure).
 */

import { NextResponse, type NextRequest } from 'next/server';

import type { CreateAnalysisRequest } from '@/lib/api/types';
import { createClient } from '@/lib/supabase/server';
import type { AnalysesRow } from '@/lib/supabase/types';

const MAX_FILE_SIZE_BYTES = 100 * 1024 * 1024;
// TODO(phase-8): backend supports 500MB after main.py update — bump
// MAX_FILE_SIZE_BYTES to 500 * 1024 * 1024 then.

const ALLOWED_EXTENSIONS = new Set(['als', 'wav', 'mp3', 'flac', 'aif', 'aiff', 'm4a']);

export async function POST(request: NextRequest) {
  const supabase = await createClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();
  if (!user) {
    return NextResponse.json({ error: 'unauthorized' }, { status: 401 });
  }

  // ── 1. Parse + validate body ───────────────────────────────────────
  let body: CreateAnalysisRequest;
  try {
    body = (await request.json()) as CreateAnalysisRequest;
  } catch {
    return NextResponse.json({ error: 'invalid_json' }, { status: 400 });
  }

  if (
    !body.storage_path ||
    !body.file_name ||
    !body.file_type ||
    typeof body.file_size_bytes !== 'number'
  ) {
    return NextResponse.json({ error: 'missing_fields' }, { status: 400 });
  }

  if (body.file_size_bytes > MAX_FILE_SIZE_BYTES) {
    return NextResponse.json(
      { error: 'file_too_large', max_bytes: MAX_FILE_SIZE_BYTES },
      { status: 413 },
    );
  }

  const ext = body.file_name.toLowerCase().split('.').pop() ?? '';
  if (!ALLOWED_EXTENSIONS.has(ext)) {
    return NextResponse.json(
      { error: 'unsupported_format', allowed: [...ALLOWED_EXTENSIONS] },
      { status: 400 },
    );
  }

  // Defense in depth: the storage policy already enforces folder-per-user
  // via the RLS WITH CHECK clause, but reject a request that names a
  // foreign path up front so the bad data never lands in the DB.
  if (!body.storage_path.startsWith(`${user.id}/`)) {
    return NextResponse.json({ error: 'invalid_storage_path' }, { status: 400 });
  }

  // ── 2. (Phase 5.6.0) Quota check removed ────────────────────────────
  // TRAX is single-tier free. Producers can upload as many tracks as
  // they want. The profiles.analyses_this_month counter is still
  // bumped by the stream proxy on completion (for analytics + a
  // future "you've analyzed N tracks" surface) but no longer gates
  // creation.

  // ── 3. Create analyses row in processing state ──────────────────────
  const trackName = stripExtension(body.file_name);
  const { data: inserted, error: insertError } = await supabase
    .from('analyses')
    .insert({
      user_id: user.id,
      file_name: body.file_name,
      file_type: ext,
      file_size_bytes: body.file_size_bytes,
      storage_path: body.storage_path,
      track_name: trackName,
      status: 'processing',
    } as Partial<AnalysesRow> as never)
    .select('id')
    .single<{ id: string }>();

  if (insertError || !inserted) {
    return NextResponse.json(
      { error: 'db_insert_failed', detail: insertError?.message ?? 'unknown' },
      { status: 500 },
    );
  }

  // Note: NO counter increment here. Quota is consumed only when the
  // stream successfully reaches `done` — see markComplete() in
  // app/api/analyses/[id]/stream/route.ts. This makes failed/abandoned
  // analyses free, matching user expectation.

  // Phase 4 redesign: client navigates straight to /analyses/[id],
  // which now owns the live-streaming UI itself via LiveDashboardView.
  // The old /processing/[id] route was retired in the same pass.
  return NextResponse.json({
    id: inserted.id,
    status: 'processing',
    redirect_to: `/analyses/${inserted.id}`,
  });
}

function stripExtension(fileName: string): string {
  const idx = fileName.lastIndexOf('.');
  return idx > 0 ? fileName.slice(0, idx) : fileName;
}
