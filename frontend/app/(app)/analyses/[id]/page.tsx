import { notFound, redirect } from 'next/navigation';
import type { Metadata } from 'next';

import { FailedView } from '@/components/analysis/FailedView/FailedView';
import { LiveBuddyView } from '@/components/buddy/LiveBuddyView/LiveBuddyView';
import type {
  AnalysisErrorCode,
  AnalysisRecord,
} from '@/lib/api/types';
import { createClient } from '@/lib/supabase/server';
import type { AnalysesRow } from '@/lib/supabase/types';

import styles from './page.module.css';

interface AnalysisPageProps {
  params: Promise<{ id: string }>;
}

/**
 * Per-row browser tab title for the Buddy view. The live useEffect in
 * LiveBuddyView keeps it in sync during streaming; this just covers
 * hard-refresh on terminal rows.
 */
export async function generateMetadata(
  { params }: AnalysisPageProps,
): Promise<Metadata> {
  const { id } = await params;
  if (!/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(id)) {
    return { title: 'TRAX' };
  }
  const supabase = await createClient();
  const { data } = await supabase
    .from('analyses')
    .select('status, file_name, track_name')
    .eq('id', id)
    .maybeSingle<Pick<AnalysesRow, 'status' | 'file_name' | 'track_name'>>();
  if (!data) return { title: 'TRAX' };

  const name = data.track_name ?? data.file_name ?? 'Analysis';
  if (data.status === 'failed') return { title: `${name} · Analysis failed · TRAX` };
  if (data.status === 'processing' || data.status === 'pending') {
    return { title: `Analyzing ${name} · TRAX` };
  }
  return { title: `${name} · TRAX` };
}

type Slice = Pick<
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
  | 'genre_fit_pct'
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
  | 'verdict'
  | 'tell_me_more'
  | 'chat_history'
>;

interface ChatMessage {
  role: 'user' | 'assistant';
  content: string;
  created_at?: string;
}

interface Expansion {
  big_thing: string;
  quick_win: string;
  honest_take: string;
}

/**
 * /analyses/[id] — Buddy view (Phase 5.2).
 *
 * The Buddy interface is now the default surface for an analysis. The
 * Phase 4 technical dashboard lives at /analyses/[id]/audit and is
 * linked from a small "See the technical audit →" link at the bottom
 * of this page.
 *
 * Branches:
 *   - 'failed'    → FailedView (Buddy doesn't apply — show the
 *                   concerned doctor and let the producer try again)
 *   - 'processing' | 'pending' → mount LiveBuddyView with streamUrl;
 *                   it opens SSE for the header chips and fetches the
 *                   verdict on completion
 *   - 'complete'  → mount LiveBuddyView with streamUrl=null; verdict /
 *                   tell_me_more / chat_history are passed in from the
 *                   row (auto-fetched on mount if verdict is missing)
 */
export default async function AnalysisPage({ params }: AnalysisPageProps) {
  const { id } = await params;

  if (!/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(id)) {
    notFound();
  }

  const supabase = await createClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();
  if (!user) redirect(`/signin?next=/analyses/${id}`);

  const { data, error } = await supabase
    .from('analyses')
    .select(
      'id, status, file_name, file_type, file_size_bytes, track_name, bpm, key, duration_seconds, detected_genre, scores, overall_score, genre_fit_pct, roadmap, comparison, mix_report, master_report, signature_traits, failed_stage, error_code, error_message, created_at, completed_at, verdict, tell_me_more, chat_history',
    )
    .eq('id', id)
    .maybeSingle<Slice>();

  if (error || !data) notFound();

  // Phase 5.6.0 — tier resolution removed. TRAX is single-tier free;
  // LiveBuddyView no longer needs a tier prop.

  const isAudio = data.file_type !== 'als';
  const record: AnalysisRecord & {
    verdict?: string | null;
    tell_me_more?: Expansion | null;
    chat_history?: ChatMessage[];
  } = {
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
    verdict: data.verdict,
    tell_me_more: data.tell_me_more as Expansion | null,
    chat_history: (data.chat_history as unknown as ChatMessage[]) ?? [],
  };

  const trackName = record.track_name ?? record.file_name;

  // ── Failed branch ───────────────────────────────────────────────────
  if (data.status === 'failed') {
    return (
      <FailedView
        trackName={trackName}
        code={data.error_code as AnalysisErrorCode | null}
        detail={data.error_message}
      />
    );
  }

  // ── Buddy (processing OR complete) ──────────────────────────────────
  const streamUrl =
    data.status === 'processing' || data.status === 'pending'
      ? `/api/analyses/${id}/stream`
      : null;

  return (
    <main className={styles.page}>
      <div className={styles.container}>
        <LiveBuddyView
          initial={record}
          streamUrl={streamUrl}
          verdictUrl={`/api/buddy/${id}/verdict`}
          expandUrl={`/api/buddy/${id}/expand`}
          chatUrl={`/api/buddy/${id}/chat`}
        />
      </div>
    </main>
  );
}
