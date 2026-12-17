'use client';

import Link from 'next/link';
import { useState } from 'react';

import { ContextualUpgradeModal } from '@/components/locks/ContextualUpgradeModal/ContextualUpgradeModal';

import styles from './AuditPaywall.module.css';

interface AuditPaywallProps {
  analysisId: string;
  trackName: string;
}

/**
 * Phase 5.4.2 — full-page paywall for /analyses/[id]/audit on free
 * tier. The Phase 5.5 "blurred preview" pattern was dropped because
 * it showed too much value — a free user could read the dimension
 * scores around the blur and get most of the audit without paying.
 *
 * This page never loads the analysis row's detail data into the
 * client. The producer sees:
 *   - Back-to-Buddy nav (same chrome the unlocked audit uses)
 *   - Track name as breadcrumb
 *   - Hero paywall card: lock icon + headline + sub + bulleted
 *     value statement + "Upgrade to Pro" CTA → ContextualUpgradeModal
 *
 * Pricing details (price + feature list) come from TIER_LIMITS via
 * the shared upgrade modal — single source of truth, no duplication.
 */
export function AuditPaywall({ analysisId, trackName }: AuditPaywallProps) {
  const [modalOpen, setModalOpen] = useState(false);

  return (
    <>
      <nav className={styles.backNav} aria-label="Back to TRAX">
        <Link href={`/analyses/${analysisId}`} className={styles.backLink}>
          <span aria-hidden="true">←</span>
          <span>Back to TRAX</span>
        </Link>
        <span className={styles.backEyebrow}>TECHNICAL AUDIT</span>
      </nav>

      <header className={styles.breadcrumb}>
        <div className={styles.breadcrumbLabel}>YOUR TRACK</div>
        <h1 className={styles.breadcrumbTitle}>{trackName}</h1>
      </header>

      <section className={styles.paywall} aria-labelledby="audit-paywall-title">
        <div className={styles.lockIcon} aria-hidden="true">
          <svg viewBox="0 0 24 24" width="28" height="28" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <rect x="4" y="11" width="16" height="10" rx="2" />
            <path d="M8 11V7a4 4 0 0 1 8 0v4" />
          </svg>
        </div>

        <div className={styles.eyebrow}>TECHNICAL AUDIT · PRO</div>
        <h2 id="audit-paywall-title" className={styles.headline}>
          The full technical audit unlocks with Pro.
        </h2>
        <p className={styles.sub}>
          See your track scored across 12 dimensions, compared to genre norms,
          with 7 specific actions to ship. Plus the strengths analysis and the
          full doctor&apos;s prescription.
        </p>

        <ul className={styles.bullets}>
          <li>Reference comparison across 19 genre signatures</li>
          <li>6 dimension scores with detailed breakdowns</li>
          <li>Strengths analysis — what&apos;s working and why</li>
          <li>Doctor&apos;s Prescription with WHY / HOW / BEFORE→AFTER per action</li>
          <li>Tell Me More — the top 3 issues on every analysis</li>
        </ul>

        <div className={styles.actions}>
          <button
            type="button"
            className={styles.upgrade}
            onClick={() => {
              console.log('[audit-paywall] upgrade clicked', { analysisId });
              setModalOpen(true);
            }}
          >
            Upgrade to Pro · $19/month
          </button>
          <Link href={`/analyses/${analysisId}`} className={styles.dismiss}>
            Back to verdict
          </Link>
        </div>

        <p className={styles.footnote}>
          Cancel anytime. Your free tier verdict + chat stay available either way.
        </p>
      </section>

      <ContextualUpgradeModal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        feature="fullAudit"
        targetTier="pro"
        source="audit-paywall"
      />
    </>
  );
}
