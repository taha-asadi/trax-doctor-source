'use client';

import { QuantusphereLogo } from '@/components/brand/QuantusphereLogo/QuantusphereLogo';

import styles from './TellMeMoreExpansion.module.css';

interface TellMeMoreExpansionProps {
  /** When loading=true and expansion=null, render the loading state
   *  with a spinning Quantusphere atom. */
  loading: boolean;
  /** The expansion payload from /api/buddy/[id]/expand. When set,
   *  renders the Quick Win + Honest Take rows. */
  expansion: {
    big_thing: string;
    quick_win: string;
    honest_take: string;
  } | null;
  /** Error message if the expansion fetch failed. */
  error?: string | null;
}

/**
 * Inline expansion below THE BIG THING when the producer clicks
 * "Tell me more". Shares the visual container with TheBigThing — same
 * glass + cyan left rail — so the verdict + quick win + honest take
 * read as ONE container, ONE doctor's opinion delivered in three
 * paragraphs. Rounded top corners are stripped so this slots
 * directly against TheBigThing above it.
 *
 * Layout: two inline rows, each with an accent-coloured eyebrow
 * label (amber for Quick Win, violet for Honest Take) followed by
 * the body text. A subtle divider sits between them.
 */
export function TellMeMoreExpansion({
  loading,
  expansion,
  error = null,
}: TellMeMoreExpansionProps) {
  if (error) {
    return (
      <section className={`${styles.section} ${styles.errorState}`}>
        <p className={styles.errorCopy}>
          Couldn&apos;t generate the expansion: {error}. Try again — sometimes the
          backend takes a couple seconds to wake up.
        </p>
      </section>
    );
  }

  if (loading && !expansion) {
    return (
      <section className={styles.section} aria-live="polite">
        <div className={styles.loadingRow}>
          <div className={styles.atomWrap}>
            <QuantusphereLogo size={36} spinning glow="subtle" />
          </div>
          <p className={styles.loadingCopy}>
            Doctor is writing out the quick win and honest take…
          </p>
        </div>
      </section>
    );
  }

  if (!expansion) return null;

  return (
    <section className={styles.section} aria-label="Tell me more expansion">
      <Row label="QUICK WIN" accent="amber" body={expansion.quick_win} />
      <Row label="HONEST TAKE" accent="violet" body={expansion.honest_take} />
    </section>
  );
}

interface RowProps {
  label: string;
  accent: 'amber' | 'violet';
  body: string;
}

function Row({ label, accent, body }: RowProps) {
  return (
    <div className={`${styles.row} ${styles[`accent_${accent}`]}`}>
      <div className={styles.rowLabel}>{label}</div>
      <p className={styles.rowBody}>{body}</p>
    </div>
  );
}
