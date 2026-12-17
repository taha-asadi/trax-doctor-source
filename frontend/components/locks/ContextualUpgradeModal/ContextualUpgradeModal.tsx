'use client';

import { useEffect } from 'react';

import { TIER_LIMITS, type SubscriptionTier } from '@/lib/tier/limits';

import styles from './ContextualUpgradeModal.module.css';

export type LockFeature =
  | 'tellMeMore'
  | 'fullAudit'
  | 'referenceComparison'
  | 'strengths'
  | 'prescription'
  | 'chatLimit'
  | 'analysisLimit'
  | 'studioAdapter';

interface ContextualUpgradeModalProps {
  open: boolean;
  onClose: () => void;
  feature: LockFeature;
  /** Tier required to unlock the feature. Drives the CTA label
   *  ("Upgrade to Pro" / "Join Studio waitlist") and the price line. */
  targetTier: Extract<SubscriptionTier, 'pro' | 'studio'>;
  /** Where in the UI the modal opened from. Logged for upsell funnel
   *  analytics (Phase 6 wires real telemetry; for now console.log). */
  source?: string;
}

/**
 * Phase 5.5 — single upgrade modal used by every lock surface
 * (blurred content, locked buttons, limit banners). Title + body
 * derive from the `feature` prop so the copy is always specific to
 * what the producer just tried to do.
 *
 * Studio CTA still routes through the existing waitlist flow
 * (StudioWaitlistModal). For now we surface a "Join Studio" CTA
 * that closes this modal + bubbles a callback the parent can use
 * to open the waitlist modal. Keeping the two modals separate keeps
 * the upgrade-modal copy focused on the value pitch + the waitlist
 * focused on email capture.
 */
export function ContextualUpgradeModal({
  open,
  onClose,
  feature,
  targetTier,
  source = 'unknown',
}: ContextualUpgradeModalProps) {
  // ESC to close.
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  // Upsell-funnel placeholder. Phase 6 wires real telemetry.
  useEffect(() => {
    if (!open) return;
    console.log('[upgrade-modal] opened', { feature, targetTier, source });
  }, [open, feature, targetTier, source]);

  if (!open) return null;

  const copy = COPY_BY_FEATURE[feature];
  const limits = TIER_LIMITS[targetTier];

  return (
    <div
      className={styles.overlay}
      role="dialog"
      aria-modal="true"
      aria-labelledby="upgrade-modal-title"
      onClick={onClose}
    >
      <div className={styles.modal} onClick={(e) => e.stopPropagation()}>
        <button
          type="button"
          className={styles.closeBtn}
          onClick={onClose}
          aria-label="Close"
        >
          ×
        </button>

        <div className={styles.eyebrow}>
          UNLOCK · {limits.displayName.toUpperCase()}
        </div>
        <h2 id="upgrade-modal-title" className={styles.title}>
          {copy.title}
        </h2>
        <p className={styles.body}>{copy.body}</p>

        <ul className={styles.bullets}>
          {tierBullets(targetTier).map((b) => (
            <li key={b} className={styles.bullet}>
              {b}
            </li>
          ))}
        </ul>

        <div className={styles.priceRow}>
          <span className={styles.price}>${limits.monthlyPriceUsd}</span>
          <span className={styles.cadence}>/month — cancel anytime</span>
        </div>

        <div className={styles.actions}>
          <button
            type="button"
            className={styles.dismiss}
            onClick={onClose}
          >
            Maybe later
          </button>
          <button
            type="button"
            className={styles.upgrade}
            onClick={() => {
              console.log('[upgrade-modal] upgrade_initiated', {
                feature,
                targetTier,
                source,
              });
              onClose();
              // Phase 6: wire Stripe checkout here. For now route to
              // /pricing so the producer sees the full comparison.
              window.location.href = '/pricing';
            }}
          >
            {targetTier === 'pro' ? 'Upgrade to Pro' : 'See Studio details'}
          </button>
        </div>
      </div>
    </div>
  );
}

interface FeatureCopy {
  title: string;
  body: string;
}

const COPY_BY_FEATURE: Record<LockFeature, FeatureCopy> = {
  tellMeMore: {
    title: 'Unlock the top 3 issues.',
    body: 'The big thing, the quick win, and the honest take — all in plain English. Pro turns the one-line verdict into a three-sentence story you can act on.',
  },
  fullAudit: {
    title: 'Unlock the full technical audit.',
    body: 'See your track scored across 12 dimensions, compared to genre norms, with 7 specific actions to ship. Reference comparison, strengths analysis, and the full doctor’s prescription.',
  },
  referenceComparison: {
    title: 'Unlock genre comparison.',
    body: 'See exactly how your track stacks against your genre’s norms — chord variety, syncopation, section pacing, track count, mix coverage — and what to fix on each dimension.',
  },
  strengths: {
    title: 'Unlock strengths analysis.',
    body: 'See what’s working in your track and which elements are carrying it. The doctor names the dimensions that are landing pro before you touch a fader.',
  },
  prescription: {
    title: 'Unlock the full prescription.',
    body: 'Seven specific actions ranked by impact, with WHY (the diagnosis), HOW (the move), and BEFORE → AFTER (what changes when you apply it).',
  },
  // Phase 5.4.2 — copy reflects the new free-tier caps (5 chat
  // messages, 1 analysis/month) and the basic-vs-full context split.
  // Pro chat doesn't just give you more rounds; it gives you rounds
  // where the LLM knows your exact bars, instruments, and chord
  // progressions.
  chatLimit: {
    title: 'Keep chatting about this track.',
    body: 'Pro gives you 30 messages per analysis — plus chat that knows your exact bars, instrument names, and chord progressions. Free chat works with track-level facts only.',
  },
  analysisLimit: {
    title: 'More tracks per month.',
    body: 'Pro unlocks 20 analyses per month and full technical depth on each — including the complete audit and Tell Me More. Cancel anytime.',
  },
  studioAdapter: {
    title: 'Studio adapter — early access.',
    body: 'Drop rough ideas into a producer template (Lange-style progressive, Joris Voorn-style melodic) and TRAX adapts the arrangement, mix prep, and signature choices. Not generated — adapted from what you brought.',
  },
};

function tierBullets(tier: Extract<SubscriptionTier, 'pro' | 'studio'>): string[] {
  if (tier === 'pro') {
    return [
      '20 analyses per month',
      '30 chat messages per analysis',
      'Tell Me More — full top 3 verdicts',
      'Complete technical audit',
    ];
  }
  return [
    '60 analyses per month',
    '50 chat messages per analysis',
    'Everything in Pro',
    'Studio adapter early access',
    'Priority support',
  ];
}
