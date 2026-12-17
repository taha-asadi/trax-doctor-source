import Link from 'next/link';
import type { Metadata } from 'next';

import { AuthCard } from '@/components/auth/AuthCard/AuthCard';
import { MagicLinkForm } from '@/components/auth/MagicLinkForm/MagicLinkForm';
import { OAuthButton } from '@/components/auth/OAuthButton/OAuthButton';

import styles from '../signin/page.module.css';

export const metadata: Metadata = {
  title: 'Sign up · TRAX Doctor',
  description:
    'Create a free TRAX Doctor account. Three analyses per month, six-dimension diagnosis, no card required.',
};

interface SignUpPageProps {
  searchParams: Promise<{ next?: string; source?: string }>;
}

export default async function SignUpPage({ searchParams }: SignUpPageProps) {
  const { next, source } = await searchParams;

  return (
    <AuthCard
      title={
        <>
          First <em>checkup is on us.</em>
        </>
      }
      subtitle="Free forever · 3 analyses per month · No card required"
      footer={
        <>
          Already have an account?
          <Link href={buildToggleHref('/signin', { next, source })}>Sign in →</Link>
        </>
      }
    >
      <div className={styles.buttons}>
        <OAuthButton provider="google" label="Sign up with Google" next={next} source={source} />
        <OAuthButton
          provider="apple"
          label="Sign up with Apple"
          disabled
          disabledHint="Apple sign-in is coming soon."
        />
      </div>

      <div className={styles.divider}>or</div>

      <MagicLinkForm buttonLabel="Sign up with email" next={next} source={source} />

      <p className={styles.fineprint}>
        By signing up you agree to our <Link href="#">Terms</Link> and{' '}
        <Link href="#">Privacy Policy</Link>.
        <br />
        Your music data stays yours · We never train models on user uploads.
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
