import Link from 'next/link';
import { notFound, redirect } from 'next/navigation';
import type { Metadata } from 'next';

import { AnalysisHeader } from '@/components/analysis/AnalysisHeader/AnalysisHeader';
import { DashboardHero } from '@/components/analysis/DashboardHero/DashboardHero';
import { DimensionGrid } from '@/components/analysis/DimensionGrid/DimensionGrid';
import { DoctorsPrescription } from '@/components/analysis/DoctorsPrescription/DoctorsPrescription';
import { FailedView } from '@/components/analysis/FailedView/FailedView';
import { LiveDashboardView } from '@/components/analysis/LiveDashboardView/LiveDashboardView';
import { MasterReportPanel } from '@/components/analysis/MasterReportPanel/MasterReportPanel';
import { MixReportPanel } from '@/components/analysis/MixReportPanel/MixReportPanel';
import { ReferenceComparison } from '@/components/analysis/ReferenceComparison/ReferenceComparison';
import { StrengthsPanel } from '@/components/analysis/StrengthsPanel/StrengthsPanel';
import type {
  AnalysisErrorCode,
  AnalysisRecord,
  ComparisonData,
  DiagnosisStrength,
  MasterReport,
  MixReport,
  RoadmapAction,
} from '@/lib/api/types';
import { createClient } from '@/lib/supabase/server';
import type { AnalysesRow } from '@/lib/supabase/types';

import styles from './page.module.css';

interface AnalysisPageProps {
  params: Promise<{ id: string }>;
}

/**
 * Per-row browser tab title for the Technical Audit route. The Phase 5
 * positioning split moved this dashboard from /analyses/[id] (now the
 * Buddy view) down to /analyses/[id]/audit — the advanced "everything
 * the engine measured" surface. Title format reflects that depth.
 */
export async function generateMetadata(
  { params }: AnalysisPageProps,
): Promise<Metadata> {
  const { id } = await params;
  if (!/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(id)) {
    return { title: 'Technical Audit · TRAX' };
  }
  const supabase = await createClient();
  const { data } = await supabase
    .from('analyses')
    .select('status, file_name, track_name')
    .eq('id', id)
    .maybeSingle<
      Pick<AnalysesRow, 'status' | 'file_name' | 'track_name'>
    >();
  if (!data) return { title: 'Technical Audit · TRAX' };

  const name = data.track_name ?? data.file_name ?? 'Analysis';
  if (data.status === 'failed') {
    return { title: `${name} — Technical Audit · Failed · TRAX` };
  }
  if (data.status === 'processing' || data.status === 'pending') {
    return { title: `Analyzing ${name} — Technical Audit · TRAX` };
  }
  return { title: `${name} — Technical Audit · TRAX` };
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
>;

/**
 * /analyses/[id]/audit — Technical Audit dashboard.
 *
 * Phase 5.4.2 — gated by tier auditAccess:
 *   - 'none' (free)  → hard paywall page; analysis data never loads
 *                       into the client, the LiveDashboardView is
 *                       never mounted. Saves bandwidth + makes the
 *                       upgrade pressure unambiguous.
 *   - 'full' (pro+)  → full Phase 4 dashboard, every section
 *                       unblurred. Same code path the audit shipped
 *                       with originally.
 *
 * Status branches (within the unlocked path):
 *   - 'failed'  → FailedView
 *   - 'processing' | 'pending' → LiveDashboardView (SSE)
 *   - 'complete' → full static dashboard
 */
export default async function AuditPage({ params }: AnalysisPageProps) {
  const { id } = await params;

  if (!/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(id)) {
    notFound();
  }

  const supabase = await createClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();
  if (!user) redirect(`/signin?next=/analyses/${id}/audit`);

  // Phase 5.6.0 — paywall branch removed. Every authenticated user
  // gets the full Phase 4 dashboard with no blurs, no locks.

  const { data, error } = await supabase
    .from('analyses')
    .select(
      'id, status, file_name, file_type, file_size_bytes, track_name, bpm, key, duration_seconds, detected_genre, scores, overall_score, genre_fit_pct, roadmap, comparison, mix_report, master_report, signature_traits, failed_stage, error_code, error_message, created_at, completed_at',
    )
    .eq('id', id)
    .maybeSingle<Slice>();

  if (error || !data) notFound();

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

  const trackName = record.track_name ?? record.file_name;

  // Shared back-link to the Buddy view (parent /analyses/[id]). Renders
  // on every status branch so producers can always escape the audit.
  const backLink = (
    <nav className={styles.backNav} aria-label="Back to TRAX">
      <Link href={`/analyses/${id}`} className={styles.backLink}>
        <span aria-hidden="true">←</span>
        <span>Back to TRAX</span>
      </Link>
      <span className={styles.backEyebrow}>TECHNICAL AUDIT</span>
    </nav>
  );

  // ── Failed branch ───────────────────────────────────────────────────
  if (data.status === 'failed') {
    return (
      <main className={styles.page}>
        <div className={styles.container}>
          {backLink}
          <FailedView
            trackName={trackName}
            code={data.error_code as AnalysisErrorCode | null}
            detail={data.error_message}
          />
        </div>
      </main>
    );
  }

  // ── Processing branch ───────────────────────────────────────────────
  if (data.status === 'processing' || data.status === 'pending') {
    return (
      <main className={styles.page}>
        <div className={styles.container}>
          {backLink}
          <LiveDashboardView initial={record} streamUrl={`/api/analyses/${id}/stream`} />
        </div>
      </main>
    );
  }

  // ── Complete branch ─────────────────────────────────────────────────
  // Phase 5.4.2: free tier was caught above by the paywall, so any
  // request that reaches here has auditAccess === 'full'. No
  // BlurredLock wrappers needed; every section renders directly.
  const comparison = (record.comparison as ComparisonData | null) ?? null;
  const roadmap = (record.roadmap as RoadmapAction[] | null) ?? null;
  const mixReport = (record.mix_report as MixReport | null) ?? null;
  const masterReport = (record.master_report as MasterReport | null) ?? null;
  // Diagnosis notes (LLM-curated strengths) are persisted under
  // signature_traits on the analyses row — that column holds the
  // structured DiagnosisStrength[] payload from action_plan.strengths.
  const diagnosisNotes =
    (record.signature_traits as DiagnosisStrength[] | null) ?? null;

  const genreFitPct =
    typeof data.genre_fit_pct === 'number'
      ? data.genre_fit_pct
      : (comparison?.overall_genre_fit ?? comparison?.genre_fit_pct ?? null);

  return (
    <main className={styles.page}>
      <div className={styles.container}>
        {backLink}
        <AnalysisHeader
          trackName={trackName}
          fileType={record.file_type}
          bpm={record.bpm}
          musicalKey={record.key}
          durationSeconds={record.duration_seconds}
          detectedGenre={record.detected_genre}
          overallScore={record.overall_score}
          analysisSource={record.analysis_source}
        />

        {isAudio ? (
          <div className={styles.audioBanner}>
            <div className={styles.audioBannerLeft}>
              <strong>Audio-based analysis.</strong>
              <span>
                {' '}
                Upload an Ableton <code>.als</code> project for track-level detail —
                per-track scoring, harmonic journey, and full MIDI prescriptions.
              </span>
            </div>
            <Link href="/upload" className={styles.audioBannerLink}>
              Upload .als
            </Link>
          </div>
        ) : null}

        {record.scores ? (
          <>
            <DashboardHero
              scores={record.scores}
              detectedGenre={record.detected_genre}
              genreFitPct={genreFitPct}
              analysisSource={record.analysis_source}
            />
            <DimensionGrid scores={record.scores} />
          </>
        ) : null}

        <ReferenceComparison comparison={comparison} />
        <StrengthsPanel comparison={comparison} />

        {/* Mix/Master only render for audio uploads — ALS sessions
            don't have audio bytes attached and the "no audio samples"
            placeholder confused producers. Gate on upload type. */}
        {isAudio ? <MixReportPanel report={mixReport} /> : null}
        {isAudio ? <MasterReportPanel report={masterReport} /> : null}

        {/* Doctor's Prescription combines LLM notes + prescribed
            actions. Lands last (climax) — both come from the same
            action_plan SSE event. */}
        <DoctorsPrescription notes={diagnosisNotes} actions={roadmap} />
      </div>
    </main>
  );
}
