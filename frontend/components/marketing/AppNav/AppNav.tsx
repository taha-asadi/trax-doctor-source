import Link from 'next/link';

import { UserAvatar } from '@/components/auth/UserAvatar/UserAvatar';
import { QuantusphereLogo } from '@/components/brand/QuantusphereLogo/QuantusphereLogo';
import { createClient } from '@/lib/supabase/server';
import type { ProfilesRow } from '@/lib/supabase/types';

import styles from './AppNav.module.css';

type NavProfile = Pick<ProfilesRow, 'full_name' | 'avatar_url' | 'tier' | 'subscription_status'>;

/**
 * Authenticated app nav. Replaces MarketingNav inside the (app) route
 * group. Renders the Quantusphere wordmark on the left, a "New analysis"
 * shortcut in the center, and a UserAvatar linking to /account on the
 * right.
 *
 * Server Component: pulls the user + profile slice (name, avatar, tier)
 * directly via the server Supabase client so the avatar renders without
 * a client-side fetch. Sign-out lives on /account (avatar click).
 */
export async function AppNav() {
  const supabase = await createClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();

  // Fetch a small profile slice for the avatar. If the row doesn't exist
  // yet (race with the handle_new_user trigger), fall back to the OAuth
  // user_metadata values.
  let fullName: string | null = null;
  let avatarUrl: string | null = null;
  let muted = true;

  if (user) {
    const { data: profile, error: profileError } = await supabase
      .from('profiles')
      .select('full_name, avatar_url, tier, subscription_status')
      .eq('id', user.id)
      .maybeSingle<NavProfile>();

    // Log explicitly — silent fallback to user_metadata masked a
    // missing GRANT on public.profiles in Phase 3 (see migration 004).
    // Don't swallow this again.
    if (profileError) {
      console.error('[AppNav] profile fetch failed', profileError);
    }

    fullName =
      profile?.full_name ??
      (typeof user.user_metadata?.full_name === 'string' ? user.user_metadata.full_name : null);
    avatarUrl =
      profile?.avatar_url ??
      (typeof user.user_metadata?.avatar_url === 'string' ? user.user_metadata.avatar_url : null);
    muted = !(profile?.tier === 'pro' && profile?.subscription_status === 'active');
  }

  return (
    <nav className={styles.nav} aria-label="App navigation">
      <div className={styles.inner}>
        <div className={styles.left}>
          <div className={styles.logo}>
            <Link href="/upload" className={styles.logoMarkLink} aria-label="TRAX home">
              <QuantusphereLogo size={36} glow="subtle" spinning className={styles.logoMark} />
            </Link>
            <a
              href="https://quantusphere.com"
              target="_blank"
              rel="noopener noreferrer"
              className={styles.logoText}
            >
              Quantusphere
            </a>
          </div>
          <div className={styles.divider} aria-hidden="true" />
          <div className={styles.product}>
            TRAX <em>Doctor</em>
          </div>
        </div>

        <div className={styles.right}>
          <Link href="/upload" className={styles.link}>
            New analysis
          </Link>
          <Link href="/analyses" className={styles.link}>
            History
          </Link>
          <Link
            href="/account"
            className={styles.avatarLink}
            aria-label={fullName ? `Account: ${fullName}` : 'Account'}
          >
            <UserAvatar
              fullName={fullName}
              email={user?.email ?? null}
              avatarUrl={avatarUrl}
              size={36}
              muted={muted}
            />
          </Link>
        </div>
      </div>
    </nav>
  );
}
