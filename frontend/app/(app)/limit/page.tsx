import Link from 'next/link';
import { redirect } from 'next/navigation';
import type { Metadata } from 'next';

import { DoctorCharacter } from '@/components/brand/DoctorCharacter/DoctorCharacter';
import { createClient } from '@/lib/supabase/server';
import type { ProfilesRow } from '@/lib/supabase/types';

import styles from './page.module.css';

export const metadata: Metadata = {
  title: 'Monthly limit reached · TRAX Doctor',
};

type Slice = Pick<
  ProfilesRow,
  'tier' | 'subscription_status' | 'analyses_this_month' | 'month_reset_at'
>;

const FREE_MONTHLY_QUOTA = 3;

function formatReset(iso: string | null | undefined): string {
  if (!iso) return 'next month';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return 'next month';
  return d.toLocaleDateString(undefined, {
    weekday: 'long',
    month: 'long',
    day: 'numeric',
  });
}

/** /limit — shown when a free-tier user has consumed all 3 monthly
 *  analyses. Sheepish doctor + upgrade CTA. If a Pro user somehow
 *  lands here, bounce to /upload (they shouldn't see this). */
export default async function LimitPage() {
  const supabase = await createClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();
  if (!user) redirect('/signin?next=/limit');

  const { data: profile } = await supabase
    .from('profiles')
    .select('tier, subscription_status, analyses_this_month, month_reset_at')
    .eq('id', user.id)
    .maybeSingle<Slice>();

  if (profile?.tier === 'pro' && profile?.subscription_status === 'active') {
    redirect('/upload');
  }

  const used = profile?.analyses_this_month ?? 0;
  const reset = formatReset(profile?.month_reset_at);

  return (
    <main className={styles.page}>
      <div className={styles.card}>
        <div className={styles.doctorWrap} aria-hidden="true">
          <DoctorCharacter state="sheepish" size={220} />
        </div>
        <div className={styles.eyebrow}>FREE TIER · {used} / {FREE_MONTHLY_QUOTA} used</div>
        <h1 className={styles.title}>
          You&apos;ve used all <em>your free analyses</em> this month.
        </h1>
        <p className={styles.body}>
          The doctor is grateful for the consultations — and a little sheepish about
          stopping you here. The quota resets on <strong>{reset}</strong>.
        </p>
        <div className={styles.options}>
          <div className={styles.optionCard}>
            <div className={styles.optionEyebrow}>UPGRADE TO PRO</div>
            <div className={styles.optionTitle}>Unlimited analyses</div>
            <div className={styles.optionBody}>
              Download every MIDI asset · Project history · TRAX Remix early access ·
              $19/month, cancel anytime.
            </div>
            <Link href="/#pricing" className={styles.upgradeBtn}>
              See Pro plan
            </Link>
          </div>
          <div className={styles.optionCard}>
            <div className={styles.optionEyebrow}>OR WAIT IT OUT</div>
            <div className={styles.optionTitle}>Free quota resets {reset}</div>
            <div className={styles.optionBody}>
              Three fresh analyses every calendar month, forever. No card required.
              Check back then.
            </div>
            <Link href="/account" className={styles.secondaryBtn}>
              Manage account
            </Link>
          </div>
        </div>
      </div>
    </main>
  );
}
