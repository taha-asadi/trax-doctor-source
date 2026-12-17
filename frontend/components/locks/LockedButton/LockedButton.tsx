'use client';

import { useState } from 'react';

import {
  ContextualUpgradeModal,
  type LockFeature,
} from '@/components/locks/ContextualUpgradeModal/ContextualUpgradeModal';
import { TIER_LIMITS, type SubscriptionTier } from '@/lib/tier/limits';

import styles from './LockedButton.module.css';

interface LockedButtonProps {
  feature: LockFeature;
  targetTier: Extract<SubscriptionTier, 'pro' | 'studio'>;
  /** Button label shown alongside the lock icon. */
  label: string;
  /** Optional secondary line below the label (small mono caption). */
  sub?: string;
  source?: string;
}

/**
 * Phase 5.5 lock style #2 — CTA button that looks like a regular
 * action but is gated by tier. Lock icon prefix + tier badge inline
 * to the right. Click opens the ContextualUpgradeModal instead of
 * performing the underlying action.
 *
 * Used in places where the locked feature has an obvious entry point
 * (Tell Me More button on Buddy for free users).
 */
export function LockedButton({
  feature,
  targetTier,
  label,
  sub,
  source,
}: LockedButtonProps) {
  const [open, setOpen] = useState(false);
  const tierLabel = TIER_LIMITS[targetTier].displayName.toUpperCase();

  return (
    <>
      <button
        type="button"
        className={styles.button}
        onClick={() => {
          console.log('[lock] clicked', { feature, targetTier, source });
          setOpen(true);
        }}
      >
        <span className={styles.iconWrap} aria-hidden="true">
          <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <rect x="4" y="11" width="16" height="10" rx="2" />
            <path d="M8 11V7a4 4 0 0 1 8 0v4" />
          </svg>
        </span>
        <span className={styles.label}>
          {label}
          <span className={styles.tierBadge}>{tierLabel}</span>
        </span>
        {sub ? <span className={styles.sub}>{sub}</span> : null}
      </button>

      <ContextualUpgradeModal
        open={open}
        onClose={() => setOpen(false)}
        feature={feature}
        targetTier={targetTier}
        source={source ?? `locked-button:${feature}`}
      />
    </>
  );
}
