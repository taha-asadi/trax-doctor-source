import Link from 'next/link';

import { QuantusphereLogo } from '@/components/brand/QuantusphereLogo/QuantusphereLogo';

import styles from './AuthNav.module.css';

/**
 * Minimal nav rendered above auth cards. CSS ported from
 * quantusphere-auth-account.html lines 134-228. No CTA, no center links —
 * just the wordmark and a single "← Back to home" link on the right.
 */
export function AuthNav() {
  return (
    <nav className={styles.nav} aria-label="Auth navigation">
      <div className={styles.inner}>
        <div className={styles.left}>
          <Link href="/" className={styles.logo}>
            <QuantusphereLogo size={36} glow="subtle" spinning className={styles.logoMark} />
            <span className={styles.logoText}>Quantusphere</span>
          </Link>
          <div className={styles.divider} aria-hidden="true" />
          <div className={styles.product}>
            TRAX <em>Doctor</em>
          </div>
        </div>
        <div className={styles.right}>
          <Link href="/" className={styles.backLink}>
            ← Back to home
          </Link>
        </div>
      </div>
    </nav>
  );
}
