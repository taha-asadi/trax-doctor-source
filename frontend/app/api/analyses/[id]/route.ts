/**
 * GET /api/analyses/[id]
 *
 * Used by the /processing/[id] page for polling and by /analyses/[id]
 * for the initial render. RLS handles cross-user isolation — if the
 * caller doesn't own the row, the query returns null and we 404.
 *
 * The shape returned matches AnalysisRecord in lib/api/types.ts.
 */

import { NextResponse, type NextRequest } from 'next/server';

import type { AnalysisRecord } from '@/lib/api/types';
import { createClient } from '@/lib/supabase/server';
import type { AnalysesRow } from '@/lib/supabase/types';

interface RouteContext {
  params: Promise<{ id: string }>;
}

type AnalysisSlice = Pick<
  AnalysesRow,
  | 'id'
  | 'status'
  | 'file_name'
  | 'file_type'
  | 'file_size_bytes'
  | 'track_name'
  | 'bpm'
  | 'key'
  | 'duration_seconds'
  | 'detected_genre'
  | 'scores'
  | 'overall_score'
  | 'roadmap'
  | 'comparison'
  | 'mix_report'
  | 'master_report'
  | 'signature_traits'
  | 'failed_stage'
  | 'error_code'
  | 'error_message'
  | 'created_at'
  | 'completed_at'
>;

export async function GET(_request: NextRequest, ctx: RouteContext) {
  const { id } = await ctx.params;

  // Minimal UUID shape check — keeps junk IDs out of the DB query.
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

  const { data, error } = await supabase
    .from('analyses')
    .select(
      'id, status, file_name, file_type, file_size_bytes, track_name, bpm, key, duration_seconds, detected_genre, scores, overall_score, roadmap, comparison, mix_report, master_report, signature_traits, failed_stage, error_code, error_message, created_at, completed_at',
    )
    .eq('id', id)
    .maybeSingle<AnalysisSlice>();

  if (error) {
    return NextResponse.json({ error: 'db_error', detail: error.message }, { status: 500 });
  }
  if (!data) {
    return NextResponse.json({ error: 'not_found' }, { status: 404 });
  }

  // Derive analysis_source from file_type since we don't have a column
  // for it yet (Phase 8 polish can add one if the audio banner needs
  // more nuance than ext-based detection).
  const isAudio = data.file_type !== 'als';
  const record: AnalysisRecord = {
    id: data.id,
    status: data.status,
    file_name: data.file_name,
    file_type: data.file_type,
    file_size_bytes: data.file_size_bytes,
    track_name: data.track_name,
    bpm: data.bpm,
    key: data.key,
    duration_seconds: data.duration_seconds,
    detected_genre: data.detected_genre,
    analysis_source: isAudio ? 'audio' : 'als',
    scores: data.scores as AnalysisRecord['scores'],
    overall_score: data.overall_score,
    roadmap: data.roadmap as AnalysisRecord['roadmap'],
    comparison: data.comparison as AnalysisRecord['comparison'],
    mix_report: data.mix_report as AnalysisRecord['mix_report'],
    master_report: data.master_report as AnalysisRecord['master_report'],
    signature_traits: data.signature_traits as AnalysisRecord['signature_traits'],
    failed_stage: data.failed_stage,
    error_code: data.error_code,
    error_message: data.error_message,
    created_at: data.created_at,
    completed_at: data.completed_at,
  };

  return NextResponse.json(record);
}
