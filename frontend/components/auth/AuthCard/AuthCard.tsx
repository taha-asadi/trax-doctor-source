import type { ReactNode } from 'react';

import { AuthDoctor } from '@/components/auth/AuthDoctor/AuthDoctor';

import styles from './AuthCard.module.css';

interface AuthCardProps {
  /** Display heading. Wrap accent words in <em> for the gradient italic. */
  title: ReactNode;
  /** Supporting line under the title. */
  subtitle?: ReactNode;
  /** Hide the floating mini doctor (used by the magic-sent confirmation). */
  hideDoctor?: boolean;
  /** Card body — OAuth buttons, divider, magic link form, etc. */
  children: ReactNode;
  /** Optional footer line under the body — "New here? Create an account →". */
  footer?: ReactNode;
}

/**
 * Glass card that holds the auth flow content. CSS ported from
 * quantusphere-auth-account.html lines 232-368.
 */
export function AuthCard({ title, subtitle, hideDoctor, children, footer }: AuthCardProps) {
  return (
    <div className={styles.page}>
      <div className={styles.card}>
        {hideDoctor ? null : <AuthDoctor />}
        <div className={styles.eyebrow}>QUANTUSPHERE · TRAX DOCTOR</div>
        <h1 className={styles.title}>{title}</h1>
        {subtitle ? <p className={styles.subtitle}>{subtitle}</p> : null}
        {children}
        {footer ? <div className={styles.toggle}>{footer}</div> : null}
      </div>
    </div>
  );
}
