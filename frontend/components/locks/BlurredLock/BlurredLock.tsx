'use client';

import { useEffect, useState } from 'react';

import {
  ContextualUpgradeModal,
  type LockFeature,
} from '@/components/locks/ContextualUpgradeModal/ContextualUpgradeModal';
import type { SubscriptionTier } from '@/lib/tier/limits';

import styles from './BlurredLock.module.css';

interface BlurredLockProps {
  /** When true, children render unblurred (locked off for this user
   *  — typically a paid tier). When false, the lock overlay applies. */
  unlocked: boolean;
  /** What this lock represents. Drives the upgrade modal copy. */
  feature: LockFeature;
  /** Tier that unlocks this feature (the CTA label). */
  targetTier: Extract<SubscriptionTier, 'pro' | 'studio'>;
  /** Short copy shown on the overlay card itself (above the CTA).
   *  Matches the spec's lock messaging per feature. */
  overlayCopy: string;
  /** Telemetry — where on the page the lock lives. */
  source?: string;
  children: React.ReactNode;
}

/**
 * Phase 5.5 lock style #1 — content section with blurred preview.
 *
 * Pattern: the section's real content renders for ~500ms (the producer
 * gets a tantalising glimpse), then a blur + dark overlay animates in
 * on top with a centered upgrade card. Click anywhere on the overlay
 * opens the ContextualUpgradeModal.
 *
 * When `unlocked={true}` (Pro/Studio user, or admin), the overlay
 * never renders and children show normally — same component drops
 * cleanly into both code paths.
 */
export function BlurredLock({
  unlocked,
  feature,
  targetTier,
  overlayCopy,
  source,
  children,
}: BlurredLockProps) {
  const [showOverlay, setShowOverlay] = useState(false);
  const [modalOpen, setModalOpen] = useState(false);

  // Brief reveal — content shows un-blurred for 500ms so the producer
  // sees a glimpse of what they're missing before the lock animates in.
  useEffect(() => {
    if (unlocked) return;
    const t = window.setTimeout(() => setShowOverlay(true), 500);
    return () => window.clearTimeout(t);
  }, [unlocked]);

  if (unlocked) {
    return <>{children}</>;
  }

  const onOverlayClick = () => {
    console.log('[lock] clicked', { feature, targetTier, source });
    setModalOpen(true);
  };

  return (
    <div className={styles.wrap}>
      <div
        className={`${styles.content} ${showOverlay ? styles.contentBlurred : ''}`}
        aria-hidden={showOverlay}
      >
        {children}
      </div>

      {showOverlay ? (
        <button
          type="button"
          className={styles.overlay}
          onClick={onOverlayClick}
          aria-label={`Unlock ${feature}`}
        >
          <div className={styles.card}>
            <div className={styles.lockIcon} aria-hidden="true">
              <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                <rect x="4" y="11" width="16" height="10" rx="2" />
                <path d="M8 11V7a4 4 0 0 1 8 0v4" />
              </svg>
            </div>
            <p className={styles.copy}>{overlayCopy}</p>
            <div className={styles.cta}>
              {targetTier === 'pro' ? 'Upgrade to Pro' : 'See Studio details'}
              <span aria-hidden="true">→</span>
            </div>
          </div>
        </button>
      ) : null}

      <ContextualUpgradeModal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        feature={feature}
        targetTier={targetTier}
        source={source ?? `blurred:${feature}`}
      />
    </div>
  );
}
