'use client';

import { QuantusphereLogo } from '@/components/brand/QuantusphereLogo/QuantusphereLogo';

import styles from './TheBigThing.module.css';

interface TheBigThingProps {
  /** The verdict sentence. null = not yet generated (renders the
   *  ACTIVE state). Empty string is treated as null. */
  verdict: string | null;
  /** Custom copy for the ACTIVE state. Optional; defaults to
   *  "Doctor is forming the verdict…". */
  activeCopy?: string;
  /** When true and we already have a verdict, animate it in with a
   *  cyan border pulse + fade. Should be true on first appearance and
   *  false on subsequent re-renders. Defaults to false; orchestrator
   *  toggles it via a one-shot effect when transitioning from
   *  active → rendered. */
  pulseOnAppear?: boolean;
  /** When true, an expansion (Quick Win + Honest Take) sits directly
   *  below this component in the DOM. We strip the bottom border
   *  radius and let the cyan left-rail extend through, so the two
   *  components read as ONE container — the doctor's verdict story
   *  rendered in three insights. */
  connected?: boolean;
}

/**
 * THE BIG THING — the hero verdict component on the Buddy page.
 *
 * Two states:
 *   ACTIVE (no verdict yet) — eyebrow + spinning Quantusphere atom +
 *     contextual copy. Same visual rhythm as SectionActiveState but
 *     scaled up (this is the page's hero element).
 *   RENDERED (verdict present) — eyebrow + headline text in serif at
 *     hero size, glass panel with cyan-accented left border. On first
 *     appearance, animates with a cyan border pulse + fade-in.
 *
 * The verdict text is the producer's anchor for the entire page —
 * everything else on the Buddy view (Tell Me More expansion, chat) is
 * downstream of this one sentence.
 */
export function TheBigThing({
  verdict,
  activeCopy = 'Doctor is forming the verdict…',
  pulseOnAppear = false,
  connected = false,
}: TheBigThingProps) {
  const has = !!(verdict && verdict.trim().length > 0);
  const connectedClass = connected ? styles.connected : '';

  if (!has) {
    return (
      <section
        className={`${styles.section} ${styles.active} ${connectedClass}`}
        aria-live="polite"
      >
        <div className={styles.eyebrow}>THE BIG THING</div>
        <div className={styles.activeBody}>
          <div className={styles.atomWrap}>
            <QuantusphereLogo size={56} spinning glow="subtle" />
          </div>
          <p className={styles.activeCopy}>{activeCopy}</p>
        </div>
      </section>
    );
  }

  return (
    <section
      className={`${styles.section} ${styles.rendered} ${connectedClass} ${pulseOnAppear ? styles.pulse : ''}`}
      aria-label="The big thing — one-sentence verdict"
    >
      <div className={styles.eyebrow}>THE BIG THING</div>
      <p className={styles.verdict}>{verdict}</p>
    </section>
  );
}
