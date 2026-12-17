import styles from './PricingComparison.module.css';

type Cell = string | true | false;

interface ComparisonRow {
  label: string;
  free: Cell;
  pro: Cell;
}

// Phase 5.4.2 — Free tightened. New quotas (1 analysis, 5 chat
// messages). Audit preview row dropped — free now hard-paywalls
// /audit instead of blurring sections. Split the chat row into
// "basic context" (free) vs "full context" (pro) so the value
// difference is explicit, not implied.
const ROWS: ComparisonRow[] = [
  { label: 'Analyses per month',           free: '1',   pro: '20'   },
  { label: 'Chat messages per analysis',   free: '5',   pro: '30'   },
  { label: 'THE BIG THING verdict',        free: true,  pro: true   },
  { label: 'Tell Me More (top 3 issues)',  free: false, pro: true   },
  { label: 'Complete technical audit',     free: false, pro: true   },
  { label: 'Buddy chat with basic context', free: true, pro: '—'    },
  { label: 'Buddy chat with full context', free: false, pro: true   },
  { label: 'Cancel anytime',               free: true,  pro: true   },
];

const TIER_HEADS = ['Free', 'Pro'] as const;

/**
 * Phase 5.4 — feature comparison. Desktop: side-by-side table.
 * Mobile/tablet (<1024px): collapses to three stacked tier lists
 * showing what each tier includes (rather than horizontally scrolling
 * a table on a small screen).
 */
export function PricingComparison() {
  return (
    <section className={styles.section} aria-label="Feature comparison">
      <header className={styles.head}>
        <div className={styles.eyebrow}>WHAT&apos;S IN EACH TIER</div>
        <h2 className={styles.headTitle}>Side-by-side comparison</h2>
      </header>

      {/* Desktop side-by-side table. CSS hides this below 1024px. */}
      <div className={styles.tableWrap}>
        <table className={styles.table}>
          <thead>
            <tr>
              <th className={styles.featureHead}>Feature</th>
              {TIER_HEADS.map((name) => (
                <th key={name} className={styles.tierHead}>
                  {name}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {ROWS.map((row) => (
              <tr key={row.label}>
                <td className={styles.featureCell}>{row.label}</td>
                <td className={styles.valueCell}><CellValue value={row.free} /></td>
                <td className={`${styles.valueCell} ${styles.proCol}`}><CellValue value={row.pro} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Mobile — three stacked tier lists. */}
      <div className={styles.stacked}>
        {TIER_HEADS.map((name) => (
          <article key={name} className={styles.tierBlock}>
            <h3 className={styles.tierBlockHead}>{name}</h3>
            <ul className={styles.tierList}>
              {ROWS.map((row) => {
                const value = row[name.toLowerCase() as 'free' | 'pro'];
                return (
                  <li
                    key={row.label}
                    className={`${styles.tierItem} ${value === false ? styles.itemOff : ''}`}
                  >
                    <span className={styles.itemValue}>
                      <CellValue value={value} />
                    </span>
                    <span className={styles.itemLabel}>{row.label}</span>
                  </li>
                );
              })}
            </ul>
          </article>
        ))}
      </div>
    </section>
  );
}

function CellValue({ value }: { value: Cell }) {
  if (value === true) {
    return <Check />;
  }
  if (value === false) {
    return <Cross />;
  }
  return <span className={styles.textValue}>{value}</span>;
}

function Check() {
  return (
    <svg
      viewBox="0 0 24 24"
      width="18"
      height="18"
      fill="none"
      stroke="currentColor"
      strokeWidth="2.4"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-label="Included"
      className={styles.iconCheck}
    >
      <polyline points="5 12 10 17 19 7" />
    </svg>
  );
}

function Cross() {
  return (
    <svg
      viewBox="0 0 24 24"
      width="16"
      height="16"
      fill="none"
      stroke="currentColor"
      strokeWidth="2.2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-label="Not included"
      className={styles.iconCross}
    >
      <line x1="6" y1="6" x2="18" y2="18" />
      <line x1="6" y1="18" x2="18" y2="6" />
    </svg>
  );
}
