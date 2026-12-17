import { redirect } from 'next/navigation';
import type { Metadata } from 'next';

import { AccountHeader } from '@/components/account/AccountHeader/AccountHeader';
import { AccountTabs } from '@/components/account/AccountTabs/AccountTabs';
import { DangerZone } from '@/components/account/DangerZone/DangerZone';
import { PreferencesCard } from '@/components/account/PreferencesCard/PreferencesCard';
import { SubscriptionCard } from '@/components/account/SubscriptionCard/SubscriptionCard';
import { signOutAction } from '@/lib/auth/actions';
import { createClient } from '@/lib/supabase/server';
import type { ProfilesRow } from '@/lib/supabase/types';

import styles from './page.module.css';

export const metadata: Metadata = {
  title: 'Account · TRAX Doctor',
};

type AccountProfile = Pick<
  ProfilesRow,
  | 'full_name'
  | 'avatar_url'
  | 'tier'
  | 'subscription_status'
  | 'analyses_this_month'
  | 'month_reset_at'
  | 'current_period_end'
  | 'email_notifications'
  | 'product_updates'
  | 'beta_features'
  | 'public_shares_enabled'
>;

const FREE_MONTHLY_QUOTA = 3;

export default async function AccountPage() {
  const supabase = await createClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();

  if (!user) {
    // Defense in depth — middleware already redirects, but if a race
    // slips through send the user to /signin.
    redirect('/signin?next=/account');
  }

  const { data: profile } = await supabase
    .from('profiles')
    .select(
      'full_name, avatar_url, tier, subscription_status, analyses_this_month, month_reset_at, current_period_end, email_notifications, product_updates, beta_features, public_shares_enabled',
    )
    .eq('id', user.id)
    .maybeSingle<AccountProfile>();

  const isPro = profile?.tier === 'pro' && profile?.subscription_status === 'active';
  const analysesThisMonth = profile?.analyses_this_month ?? 0;
  const quotaRemaining = isPro
    ? Number.POSITIVE_INFINITY
    : Math.max(0, FREE_MONTHLY_QUOTA - analysesThisMonth);
  const resetDate = isPro
    ? (profile?.current_period_end ?? null)
    : (profile?.month_reset_at ?? null);

  return (
    <main className={styles.page}>
      <AccountHeader
        email={user.email ?? ''}
        fullName={profile?.full_name ?? null}
        avatarUrl={profile?.avatar_url ?? null}
        isPro={isPro}
      />

      <AccountTabs />

      <section className={styles.section} id="subscription">
        <div className={styles.sectionHead}>
          <div className={styles.eyebrow}>CURRENT PLAN</div>
          <h2 className={styles.title}>Subscription</h2>
        </div>
        <SubscriptionCard
          isPro={isPro}
          analysesThisMonth={analysesThisMonth}
          quotaRemaining={isPro ? Number.POSITIVE_INFINITY : quotaRemaining}
          resetDate={resetDate}
        />
      </section>

      <section className={styles.section} id="preferences">
        <div className={styles.sectionHead}>
          <div className={styles.eyebrow}>PREFERENCES</div>
          <h2 className={styles.title}>Settings</h2>
        </div>
        <PreferencesCard
          isPro={isPro}
          initialValues={{
            email_notifications: profile?.email_notifications ?? true,
            product_updates: profile?.product_updates ?? false,
            beta_features: profile?.beta_features ?? false,
            public_shares_enabled: profile?.public_shares_enabled ?? true,
          }}
        />
      </section>

      <section className={styles.section} id="privacy">
        <div className={styles.sectionHead}>
          <div className={styles.eyebrow}>SESSION</div>
          <h2 className={styles.title}>Signed in as</h2>
        </div>
        <div className={styles.sessionRow}>
          <div>
            <div className={styles.sessionEmail}>{user.email}</div>
            <div className={styles.sessionMeta}>
              Tier: {profile?.tier ?? 'free'} · Status: {profile?.subscription_status ?? 'inactive'}
            </div>
          </div>
          <form action={signOutAction}>
            <button type="submit" className={styles.signOutBtn}>
              Sign out
            </button>
          </form>
        </div>
      </section>

      <DangerZone />
    </main>
  );
}
