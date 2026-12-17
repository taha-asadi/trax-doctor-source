'use client';

import { useState } from 'react';

import {
  ContextualUpgradeModal,
  type LockFeature,
} from '@/components/locks/ContextualUpgradeModal/ContextualUpgradeModal';
import type { SubscriptionTier } from '@/lib/tier/limits';

import styles from './LimitBanner.module.css';

interface LimitBannerProps {
  feature: LockFeature;
  targetTier: Extract<SubscriptionTier, 'pro' | 'studio'>;
  /** Headline shown in bold at the start of the banner. */
  headline: string;
  /** Body copy following the headline. */
  body: string;
  /** Optional dismiss handler. When omitted, the banner has no
   *  "Maybe later" — the producer can only act on the upgrade CTA. */
  onDismiss?: () => void;
  source?: string;
}

/**
 * Phase 5.5 lock style #3 — full-width amber banner for hard limits.
 *
 * Shows above the chat input when the per-analysis message cap is
 * hit, and on /upload when the monthly analysis cap is hit. Renders
 * the headline + body copy, the upgrade CTA, and an optional dismiss
 * link. Click the upgrade CTA → opens the ContextualUpgradeModal.
 */
export function LimitBanner({
  feature,
  targetTier,
  headline,
  body,
  onDismiss,
  source,
}: LimitBannerProps) {
  const [open, setOpen] = useState(false);

  return (
    <>
      <div className={styles.banner} role="status" aria-live="polite">
        <div className={styles.body}>
          <strong className={styles.headline}>{headline}</strong>
          <span> {body}</span>
        </div>
        <div className={styles.actions}>
          {onDismiss ? (
            <button
              type="button"
              className={styles.dismiss}
              onClick={onDismiss}
            >
              Maybe later
            </button>
          ) : null}
          <button
            type="button"
            className={styles.upgrade}
            onClick={() => {
              console.log('[lock] clicked', { feature, targetTier, source });
              setOpen(true);
            }}
          >
            {targetTier === 'pro' ? 'Upgrade to Pro' : 'See Studio'}
          </button>
        </div>
      </div>

      <ContextualUpgradeModal
        open={open}
        onClose={() => setOpen(false)}
        feature={feature}
        targetTier={targetTier}
        source={source ?? `limit-banner:${feature}`}
      />
    </>
  );
}
