'use client';

import { QuantusphereLogo } from '@/components/brand/QuantusphereLogo/QuantusphereLogo';

import styles from './SectionActiveState.module.css';

interface SectionActiveStateProps {
  /** Section eyebrow label — e.g. "DOCTOR'S PRESCRIPTION", "REFERENCE COMPARISON". */
  label: string;
  /** One-line contextual copy describing what's being computed right
   *  now. Step-aware: "Comparing your session to Progressive Trance
   *  norms…" is more useful than a generic "Loading…". */
  copy: string;
  /** Live streaming diagnosis prose. Only set when the AI step is
   *  firing in the section that should host the prose (the
   *  Prescription section). When non-empty, renders below the copy
   *  line with a blinking cursor. */
  prose?: string;
}

/**
 * The ACTIVE state for any analysis section. Renders the section
 * eyebrow + the spinning Quantusphere brand atom + one-line copy +
 * optional live prose. NEVER renders gray skeleton bars — that visual
 * was confusing producers ("is it broken or working?"). The atom is
 * the shared "Quantusphere is thinking" signal across every active
 * section, reinforcing brand identity instead of looking like a
 * generic spinner.
 *
 * Hidden sections don't mount at all (callers gate rendering at the
 * page level). This component owns the ACTIVE state only.
 */
export function SectionActiveState({ label, copy, prose }: SectionActiveStateProps) {
  const hasProse = (prose ?? '').trim().length > 0;

  return (
    <section className={styles.section} aria-live="polite">
      <div className={styles.label}>{label}</div>

      <div className={styles.body}>
        {/* The spinning atom uses a faster-than-default rotation when
            mounted as a loading indicator — the module CSS overrides
            the default 9s spin to ~3.5s so it reads as "actively
            working" rather than ambient brand. */}
        <div className={styles.logoWrap}>
          <QuantusphereLogo size={48} spinning glow="subtle" />
        </div>
        <p className={styles.copy}>{copy}</p>
      </div>

      {hasProse ? (
        <div className={styles.proseWrap}>
          <pre className={styles.prose}>
            {prose}
            <span className={styles.cursor} aria-hidden="true" />
          </pre>
        </div>
      ) : null}
    </section>
  );
}
