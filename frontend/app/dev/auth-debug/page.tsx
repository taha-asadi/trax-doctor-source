import { notFound } from 'next/navigation';
import type { Metadata } from 'next';

import { createClient } from '@/lib/supabase/server';

import styles from './page.module.css';

export const metadata: Metadata = {
  title: 'auth-debug · dev only',
  robots: { index: false, follow: false },
};

/**
 * Dev-only diagnostic page. Gated behind NEXT_PUBLIC_DEV_FIXTURES=true
 * — otherwise returns a 404 so production builds don't expose JWT
 * claims or profile internals.
 *
 * Useful for verifying:
 *   - The handle_new_user trigger fires (profile row exists right after
 *     a fresh sign-up).
 *   - JWT claims match what useTier reads (tier, subscription_status,
 *     analyses_this_month).
 *   - Cookie persistence across hard reloads.
 */
export default async function AuthDebugPage() {
  if (process.env.NEXT_PUBLIC_DEV_FIXTURES !== 'true') {
    notFound();
  }

  const supabase = await createClient();
  const {
    data: { user },
    error: userError,
  } = await supabase.auth.getUser();

  let profile: Record<string, unknown> | null = null;
  let profileError: string | null = null;
  if (user) {
    // TODO(phase-8): select('*') returns "permission denied for table
    // profiles" even with a valid session, while AppNav's narrower
    // select('full_name, avatar_url, ...') succeeds on the same row.
    // Likely a column-level GRANT or Supabase role-default issue —
    // investigate once the polish pass runs. Not a blocker; the page
    // still shows the row when queried via specific columns.
    const { data, error } = await supabase
      .from('profiles')
      .select('*')
      .eq('id', user.id)
      .maybeSingle();
    profile = (data as Record<string, unknown> | null) ?? null;
    profileError = error ? error.message : null;
  }

  return (
    <main className={styles.page}>
      <h1 className={styles.title}>auth-debug</h1>
      <p className={styles.warn}>
        Dev-only diagnostic. Disabled when <code>NEXT_PUBLIC_DEV_FIXTURES</code> is not set. Do not
        screenshot — contains JWT claims.
      </p>

      <Section title="auth.users (server getUser)">
        {userError ? (
          <div className={styles.error}>getUser error: {userError.message}</div>
        ) : !user ? (
          <div className={styles.muted}>Not signed in.</div>
        ) : (
          <pre className={styles.pre}>
            {JSON.stringify(
              {
                id: user.id,
                email: user.email,
                provider: user.app_metadata.provider,
                providers: user.app_metadata.providers,
                user_metadata: user.user_metadata,
                created_at: user.created_at,
                last_sign_in_at: user.last_sign_in_at,
                email_confirmed_at: user.email_confirmed_at,
              },
              null,
              2,
            )}
          </pre>
        )}
      </Section>

      <Section title="public.profiles (RLS-scoped)">
        {!user ? (
          <div className={styles.muted}>Sign in to see profile row.</div>
        ) : profileError ? (
          <div className={styles.error}>profiles error: {profileError}</div>
        ) : !profile ? (
          <div className={styles.error}>
            No profile row found. The handle_new_user trigger may have failed — check migration 001
            and Supabase logs.
          </div>
        ) : (
          <pre className={styles.pre}>{JSON.stringify(profile, null, 2)}</pre>
        )}
      </Section>

      <Section title="env (NEXT_PUBLIC_ only)">
        <pre className={styles.pre}>
          {JSON.stringify(
            {
              NEXT_PUBLIC_SITE_URL: process.env.NEXT_PUBLIC_SITE_URL,
              NEXT_PUBLIC_SUPABASE_URL: process.env.NEXT_PUBLIC_SUPABASE_URL,
              NEXT_PUBLIC_DEV_FIXTURES: process.env.NEXT_PUBLIC_DEV_FIXTURES,
            },
            null,
            2,
          )}
        </pre>
      </Section>
    </main>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className={styles.section}>
      <h2 className={styles.sectionTitle}>{title}</h2>
      <div className={styles.sectionBody}>{children}</div>
    </section>
  );
}
