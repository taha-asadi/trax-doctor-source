'use client';

import { useEffect } from 'react';

import styles from './ProUpgradeModal.module.css';

interface ProUpgradeModalProps {
  open: boolean;
  onClose: () => void;
}

/**
 * Phase 5.4 — stub modal for the "Go Pro" CTA. Stripe checkout lands
 * in Phase 6. For now this is a transparent placeholder: tells the
 * producer the path is real, dates the launch, lets them dismiss.
 *
 * Same modal chrome pattern as StudioWaitlistModal so the two
 * paid-tier CTAs feel like one design system rather than separate
 * one-off UIs.
 */
export function ProUpgradeModal({ open, onClose }: ProUpgradeModalProps) {
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div
      className={styles.overlay}
      role="dialog"
      aria-modal="true"
      aria-labelledby="pro-modal-title"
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

        <div className={styles.eyebrow}>PRO — COMING SOON</div>
        <h2 id="pro-modal-title" className={styles.title}>
          Stripe checkout lands in the next phase.
        </h2>
        <p className={styles.body}>
          The Pro tier is fully built — full Tell Me More expansion, complete
          technical audit, 20 analyses + 30 chat messages per analysis,
          everything ready to ship. We&apos;re wiring the billing flow next.
          When checkout opens you&apos;ll see a clear upgrade path from your
          account page.
        </p>
        <div className={styles.note}>
          <strong>For now:</strong> sign up free and the dashboard is yours.
          When Pro opens we&apos;ll email you with a one-click upgrade link.
        </div>

        <div className={styles.actions}>
          <button type="button" className={styles.dismiss} onClick={onClose}>
            Got it
          </button>
        </div>
      </div>
    </div>
  );
}
