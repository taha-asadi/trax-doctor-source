import Link from 'next/link';

import styles from './LandingFooter.module.css';

interface FooterLink {
  href: string;
  label: string;
}

const LINKS: FooterLink[] = [
  { href: '/upload', label: 'Upload' },
  { href: '/privacy', label: 'Privacy' },
  { href: '/terms', label: 'Terms' },
];

/**
 * Phase 5.3 — minimal landing footer. Four utility links + a
 * copyright line. Sits below the marketing sections; the dashboard
 * pages use their own chrome instead.
 */
export function LandingFooter() {
  const year = new Date().getFullYear();
  return (
    <footer className={styles.footer}>
      <div className={styles.inner}>
        <nav className={styles.links} aria-label="Footer">
          {LINKS.map((l) => (
            <Link key={l.href} href={l.href} className={styles.link}>
              {l.label}
            </Link>
          ))}
        </nav>
        <p className={styles.copy}>© {year} Quantasphere LLC</p>
      </div>
    </footer>
  );
}
