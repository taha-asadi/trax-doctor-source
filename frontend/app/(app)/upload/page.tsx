import { redirect } from 'next/navigation';
import type { Metadata } from 'next';

import { DoctorCharacter } from '@/components/brand/DoctorCharacter/DoctorCharacter';
import { UploadFlow } from '@/components/upload/UploadFlow/UploadFlow';
import { createClient } from '@/lib/supabase/server';
import type { ProfilesRow } from '@/lib/supabase/types';

import styles from './page.module.css';

export const metadata: Metadata = {
  title: 'New analysis · TRAX Doctor',
};

interface UploadPageProps {
  searchParams: Promise<{ source?: string }>;
}

type ProfileQuotaSlice = Pick<
  ProfilesRow,
  'tier' | 'subscription_status' | 'analyses_this_month' | 'month_reset_at'
>;

const FREE_MONTHLY_QUOTA = 3;
const DEMO_LABEL = 'Try a demo track';

export default async function UploadPage({ searchParams }: UploadPageProps) {
  const { source } = await searchParams;
  const fromLandingCta = source === 'landing-cta';

  const supabase = await createClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();
  if (!user) {
    // Middleware should catch this — defense in depth.
    redirect('/signin?next=/upload');
  }

  const { data: profile } = await supabase
    .from('profiles')
    .select('tier, subscription_status, analyses_this_month, month_reset_at')
    .eq('id', user.id)
    .maybeSingle<ProfileQuotaSlice>();

  const isPro =
    profile?.tier === 'pro' && profile?.subscription_status === 'active';
  const used = profile?.analyses_this_month ?? 0;
  const remaining = isPro ? Number.POSITIVE_INFINITY : Math.max(0, FREE_MONTHLY_QUOTA - used);

  // Hard block: free tier with 0 remaining → /limit. This duplicates the
  // POST /api/analyses 402 path; bouncing here saves a render + a failed
  // upload attempt.
  if (!isPro && remaining <= 0) {
    redirect('/limit');
  }

  const resetDate = formatResetDate(profile?.month_reset_at);
  const lastFree = !isPro && remaining === 1;

  return (
    <main className={styles.page}>
      <div className={styles.container}>
        <header className={styles.header}>
          <div className={styles.eyebrow}>NEW ANALYSIS</div>
          <h1 className={styles.title}>
            Drop a track. <em>The doctor will see you now.</em>
          </h1>
          <p className={styles.subtitle}>
            Ableton .als gets the deepest analysis. Audio files (.wav/.mp3/.flac/.aif/.m4a)
            run through the audio-only pipeline.
          </p>
        </header>

        {fromLandingCta ? (
          <div className={styles.firstAnalysis}>
            <span className={styles.firstAnalysisDot} />
            <strong>First analysis is on us</strong>
            <span>· three free analyses per month while you check us out.</span>
          </div>
        ) : null}

        {lastFree ? (
          <div className={styles.lastFree}>
            <span className={styles.lastFreeBadge}>HEADS UP</span>
            <span>
              This is your <strong>last free analysis</strong> of the month. Quota resets
              on {resetDate}.
            </span>
          </div>
        ) : null}

        <div className={styles.grid}>
          <div className={styles.dropColumn}>
            <UploadFlow userId={user.id} />
            <div className={styles.demoRow}>
              <span className={styles.demoLabel}>Or →</span>
              <button type="button" className={styles.demoBtn} disabled title="Demo lands in Phase 8 — Nitonia .als preview.">
                {DEMO_LABEL}
                <span className={styles.demoBadge}>Coming soon</span>
              </button>
            </div>

            <div className={styles.quota}>
              {isPro ? (
                <>
                  <span className={styles.quotaDot} />
                  <strong>Pro</strong>
                  <span>· Unlimited analyses</span>
                </>
              ) : (
                <>
                  <span
                    className={`${styles.quotaDot} ${remaining === 1 ? styles.quotaDotWarn : ''}`}
                  />
                  <strong>
                    {used} / {FREE_MONTHLY_QUOTA}
                  </strong>
                  <span>used this month</span>
                  <span className={styles.quotaSep}>·</span>
                  <span>resets {resetDate}</span>
                </>
              )}
            </div>
          </div>

          <div className={styles.doctorColumn} aria-hidden="true">
            <div className={styles.doctorGlow} />
            <DoctorCharacter
              state="idle"
              size={320}
              className={styles.doctorCharacter}
            />
            <div className={styles.doctorBadge}>Ready to listen</div>
          </div>
        </div>
      </div>
    </main>
  );
}

function formatResetDate(iso: string | null | undefined): string {
  if (!iso) return 'next month';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return 'next month';
  return d.toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
}
