import Link from 'next/link';

import { QuantusphereLogo } from '@/components/brand/QuantusphereLogo/QuantusphereLogo';

import styles from './MarketingNav.module.css';

export interface MarketingNavLink {
  href: string;
  label: string;
}

export interface MarketingNavProps {
  /** Anchor links shown in the desktop nav center. */
  links?: MarketingNavLink[];
  /** Sign-in href. */
  signInHref?: string;
  /** Primary CTA href + label. */
  cta?: { href: string; label: string };
  /** Set true after the IntroSequence finishes its fly-to-nav to fade in
   *  the logo mark. Defaults to false (mark stays hidden). */
  logoReady?: boolean;
}

const DEFAULT_LINKS: MarketingNavLink[] = [
  { href: '#problem', label: 'How it works' },
  { href: '#analysis', label: 'What it hears' },
];

/**
 * Sticky marketing header — visible on every public-facing page.
 *
 * Visual reference: docs/handoff/mockups/quantusphere-landing.html lines
 * 265-396 (CSS) and 1944-1985 (markup).
 *
 * The Quantusphere mark inside the nav uses id="nav-logo-mark" — this is
 * the target the IntroSequence reads via getBoundingClientRect() for its
 * fly-to-nav animation. Don't rename without updating IntroSequence.
 */
export function MarketingNav({
  links = DEFAULT_LINKS,
  signInHref = '#',
  cta = { href: '#', label: 'Start free' },
  logoReady = false,
}: MarketingNavProps) {
  return (
    <nav className={styles.nav} aria-label="Primary" data-marketing-nav>
      <div className={styles.inner}>
        <div className={styles.left}>
          <div className={styles.logo}>
            <Link href="/" className={styles.logoMarkLink} aria-label="TRAX home">
              <QuantusphereLogo
                id="nav-logo-mark"
                size={36}
                glow="subtle"
                spinning
                className={`${styles.logoMark} ${logoReady ? styles.logoReady : ''}`}
              />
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

        <div className={styles.center}>
          {links.map((link) => (
            <a key={link.href} href={link.href} className={styles.link}>
              {link.label}
            </a>
          ))}
        </div>

        <div className={styles.right}>
          <a href={signInHref} className={styles.signIn}>
            Sign in
          </a>
          <a href={cta.href} className={styles.cta}>
            {cta.label}
          </a>
        </div>
      </div>
    </nav>
  );
}
