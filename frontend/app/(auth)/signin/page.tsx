import Link from 'next/link';
import type { Metadata } from 'next';

import { AuthCard } from '@/components/auth/AuthCard/AuthCard';
import { MagicLinkForm } from '@/components/auth/MagicLinkForm/MagicLinkForm';
import { OAuthButton } from '@/components/auth/OAuthButton/OAuthButton';

import styles from './page.module.css';

export const metadata: Metadata = {
  title: 'Sign in · TRAX Doctor',
  description:
    'Sign in to TRAX Doctor with Google or a magic link to continue your track analyses.',
};

interface SignInPageProps {
  searchParams: Promise<{ next?: string; source?: string; error?: string }>;
}

export default async function SignInPage({ searchParams }: SignInPageProps) {
  const { next, source, error } = await searchParams;

  return (
    <AuthCard
      title={
        <>
          Welcome <em>back, doctor.</em>
        </>
      }
      subtitle="Sign in to continue your analyses"
      footer={
        <>
          New to TRAX Doctor?
          <Link href={buildToggleHref('/signup', { next, source })}>Create an account →</Link>
        </>
      }
    >
      {error ? (
        <div className={styles.errorBanner}>
          {error === 'callback'
            ? "Couldn't complete sign-in. Please try again."
            : error === 'missing_code'
              ? 'The sign-in link is incomplete. Try sending a fresh magic link.'
              : 'Something went wrong. Please try again.'}
        </div>
      ) : null}

      <div className={styles.buttons}>
        <OAuthButton provider="google" label="Continue with Google" next={next} source={source} />
        <OAuthButton
          provider="apple"
          label="Continue with Apple"
          disabled
          disabledHint="Apple sign-in is coming soon."
        />
      </div>

      <div className={styles.divider}>or</div>

      <MagicLinkForm buttonLabel="Email me a magic link" next={next} source={source} />

      <p className={styles.fineprint}>
        We&apos;ll send a one-time sign-in link to your inbox. No password to remember, ever.
      </p>
    </AuthCard>
  );
}

function buildToggleHref(base: string, params: { next?: string; source?: string }): string {
  const search = new URLSearchParams();
  if (params.next) search.set('next', params.next);
  if (params.source) search.set('source', params.source);
  const qs = search.toString();
  return qs ? `${base}?${qs}` : base;
}
