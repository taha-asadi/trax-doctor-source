import Link from 'next/link';

import styles from './SubscriptionCard.module.css';

interface SubscriptionCardProps {
  isPro: boolean;
  analysesThisMonth: number;
  quotaRemaining: number;
  /** ISO date of next renewal or quota reset. */
  resetDate: string | null;
  /** Pro-only — number of MIDI assets generated this month (Phase 2 default 0). */
  midiAssetsGenerated?: number;
}

const FREE_MONTHLY_QUOTA = 3;

function formatDateShort(iso: string | null): string {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '—';
  return d.toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
}

function formatDateLong(iso: string | null): string {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '—';
  return d.toLocaleDateString(undefined, {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  });
}

/** Subscription summary card. Renders the Pro state when isPro is true,
 *  otherwise the Free state with an inline upgrade banner. Both variants
 *  share .sub-stats markup; only the colors / actions differ. */
export function SubscriptionCard({
  isPro,
  analysesThisMonth,
  quotaRemaining,
  resetDate,
  midiAssetsGenerated = 0,
}: SubscriptionCardProps) {
  if (isPro) {
    return (
      <div className={styles.proCard}>
        <div className={styles.head}>
          <div>
            <div className={`${styles.badge} ${styles.badgeActive}`}>PRO · ACTIVE</div>
            <div className={styles.tierName}>Pro</div>
            <div className={styles.tierPrice}>
              <strong>$19</strong> / month
            </div>
          </div>
          <div className={styles.renewal}>
            <div className={styles.renewalLabel}>RENEWS</div>
            <div className={styles.renewalDate}>{formatDateLong(resetDate)}</div>
          </div>
        </div>

        <div className={styles.stats}>
          <div className={styles.stat}>
            <div className={styles.statNum}>{analysesThisMonth}</div>
            <div className={styles.statLabel}>Analyses this month</div>
          </div>
          <div className={styles.stat}>
            <div className={styles.statNum}>∞</div>
            <div className={styles.statLabel}>Remaining</div>
          </div>
          <div className={styles.stat}>
            <div className={styles.statNum}>{midiAssetsGenerated}</div>
            <div className={styles.statLabel}>MIDI assets generated</div>
          </div>
        </div>

        <div className={styles.actions}>
          <button type="button" className={styles.actionBtn} disabled>
            Download invoice
          </button>
          <button type="button" className={styles.actionBtn} disabled>
            Update payment
          </button>
          <button type="button" className={`${styles.actionBtn} ${styles.danger}`} disabled>
            Cancel subscription
          </button>
        </div>
        <p className={styles.phaseNote}>Billing actions wire up in Phase 7.</p>
      </div>
    );
  }

  // Free state
  return (
    <div className={styles.freeCard}>
      <div className={styles.head}>
        <div>
          <div className={`${styles.badge} ${styles.badgeFree}`}>FREE</div>
          <div className={`${styles.tierName} ${styles.tierNameMuted}`}>Free</div>
          <div className={styles.tierPrice}>
            <strong>$0</strong> / forever
          </div>
        </div>
      </div>

      <div className={styles.stats}>
        <div className={styles.stat}>
          <div className={`${styles.statNum} ${styles.statNumAmber}`}>
            {analysesThisMonth} / {FREE_MONTHLY_QUOTA}
          </div>
          <div className={styles.statLabel}>Analyses used this month</div>
        </div>
        <div className={styles.stat}>
          <div className={styles.statNum}>{quotaRemaining}</div>
          <div className={styles.statLabel}>Remaining</div>
        </div>
        <div className={styles.stat}>
          <div className={styles.statNum}>{formatDateShort(resetDate)}</div>
          <div className={styles.statLabel}>Resets on</div>
        </div>
      </div>

      <div className={styles.upgradeBanner}>
        <div>
          <div className={styles.upgradeHeadline}>Get unlimited analyses</div>
          <div className={styles.upgradeBody}>
            Download every MIDI asset · Project history · TRAX Remix early access
          </div>
        </div>
        <Link href="/#pricing" className={styles.upgradeBtn}>
          Upgrade to Pro
        </Link>
      </div>
    </div>
  );
}
