import type { Metadata } from 'next';

import { AuthCard } from '@/components/auth/AuthCard/AuthCard';
import { ResendMagicLinkButton } from '@/components/auth/ResendMagicLinkButton/ResendMagicLinkButton';

import styles from './page.module.css';

export const metadata: Metadata = {
  title: 'Check your inbox · TRAX Doctor',
};

interface MagicSentPageProps {
  searchParams: Promise<{ email?: string; next?: string; source?: string }>;
}

export default async function MagicSentPage({ searchParams }: MagicSentPageProps) {
  const { email, next, source } = await searchParams;

  return (
    <AuthCard
      title={
        <>
          Magic link <em>sent.</em>
        </>
      }
      subtitle={
        <>
          We sent a one-time sign-in link to
          <br />
          <strong className={styles.email}>{email ?? 'your inbox'}</strong>
        </>
      }
      hideDoctor
    >
      <div className={styles.sentIcon} aria-hidden="true">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M22 2L11 13M22 2l-7 20-4-9-9-4 20-7z" />
        </svg>
      </div>

      <div className={styles.steps}>
        <div className={styles.stepsLabel}>NEXT STEPS</div>
        <ol className={styles.stepsList}>
          <li>
            <span className={styles.stepNum}>1</span>
            Open your email inbox
          </li>
          <li>
            <span className={styles.stepNum}>2</span>
            Click the magic link from Quantusphere
          </li>
          <li>
            <span className={styles.stepNum}>3</span>
            You&apos;ll be signed in automatically
          </li>
        </ol>
      </div>

      <p className={styles.fineprint}>Link expires in 15 minutes for security.</p>

      <ResendMagicLinkButton email={email} next={next} source={source} />
    </AuthCard>
  );
}
