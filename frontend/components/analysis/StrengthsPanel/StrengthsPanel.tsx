import type { ComparisonData } from '@/lib/api/types';

import styles from './StrengthsPanel.module.css';

interface StrengthsPanelProps {
  comparison: ComparisonData | null;
}

/**
 * "What's working." Two cards from the comparison engine — same data
 * layer, same arrival time:
 *
 *   DATA-GROUNDED (mint)    — comparison.standout_strengths
 *   STYLE SIGNATURE (violet)— comparison.style_signatures
 *
 * The LLM-curated diagnosis notes used to live here as a third card,
 * but those come from a different data layer (action_plan event, much
 * later arrival) so they were moved into the Doctor's Prescription
 * section where they belong alongside the prescribed actions.
 *
 * Cards always render in fixed positions. If a card has no data, it
 * shows informative empty-state copy — never disappears.
 */
export function StrengthsPanel({ comparison }: StrengthsPanelProps) {
  const standout = comparison?.standout_strengths ?? [];
  const signatures = comparison?.style_signatures ?? [];
  const total = standout.length + signatures.length;

  const headerTitle =
    total === 0
      ? 'Nothing to call out yet.'
      : `${total} thing${total === 1 ? '' : 's'} working in your favour.`;

  return (
    <section className={styles.section} id="strengths">
      <Head label="STRENGTHS" title={headerTitle} />

      <div className={styles.grid}>
        <DataGroundedCard items={standout} />
        <StyleSignatureCard items={signatures} />
      </div>
    </section>
  );
}

// ── Card 1: Data-grounded (KB-comparison strengths) ────────────────

function DataGroundedCard({ items }: { items: string[] }) {
  return (
    <article className={`${styles.card} ${styles.accent_mint}`}>
      <div className={styles.cardHead}>
        <div className={styles.cardLabel}>DATA-GROUNDED</div>
        <div className={styles.cardSub}>From the 19-genre KB comparison</div>
      </div>
      {items.length > 0 ? (
        <ul className={styles.list}>
          {items.map((it, i) => (
            <li key={i} className={styles.item}>
              <span className={styles.bullet} aria-hidden="true" />
              <span>{it}</span>
            </li>
          ))}
        </ul>
      ) : (
        <p className={styles.cardEmpty}>
          No standout dimensions landed in the genre norm band this round.
          Sit closer to your genre&apos;s p25–p75 on more dimensions to unlock
          confident praise here.
        </p>
      )}
    </article>
  );
}

// ── Card 2: Style signature (intentional out-of-norm patterns) ─────

function StyleSignatureCard({ items }: { items: string[] }) {
  return (
    <article className={`${styles.card} ${styles.accent_violet}`}>
      <div className={styles.cardHead}>
        <div className={styles.cardLabel}>STYLE SIGNATURE</div>
        <div className={styles.cardSub}>Out-of-norm patterns that define your sound</div>
      </div>
      {items.length > 0 ? (
        <ul className={styles.list}>
          {items.map((it, i) => (
            <li key={i} className={styles.item}>
              <span className={styles.bullet} aria-hidden="true" />
              <span>{it}</span>
            </li>
          ))}
        </ul>
      ) : (
        <p className={styles.cardEmpty}>
          No style signatures fired for this track. Signatures are
          deliberate, intentional out-of-norm patterns — e.g. trance parking
          on one chord through the drop. They unlock as you lean further
          into your genre&apos;s identity.
        </p>
      )}
    </article>
  );
}

function Head({ label, title }: { label: string; title: string }) {
  return (
    <header className={styles.head}>
      <div className={styles.headLabel}>{label}</div>
      <h2 className={styles.headTitle}>{title}</h2>
    </header>
  );
}
