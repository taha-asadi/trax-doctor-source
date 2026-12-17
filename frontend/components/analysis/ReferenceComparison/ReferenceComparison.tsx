import type { ComparisonData, ComparisonDimension, ComparisonPosition } from '@/lib/api/types';

import styles from './ReferenceComparison.module.css';

interface ReferenceComparisonProps {
  comparison: ComparisonData | null;
  /** Streaming-in-progress flag. When true + comparison null, renders
   *  an empty ring + skeleton dimension rows instead of the
   *  "not enough data" empty state. */
  pending?: boolean;
}

const POSITION_LABEL: Record<ComparisonPosition, string> = {
  within_range: 'IN RANGE',
  below_range: 'BELOW NORM',
  above_range: 'ABOVE NORM',
  extreme_low: 'WAY BELOW',
  extreme_high: 'WAY ABOVE',
};

/**
 * "How you compare to the genre." Two-column layout: ring on the
 * left showing overall genre fit %, dimension list on the right
 * showing per-pattern percentile vs the KB norm band. Growth
 * opportunities + style signatures stack underneath.
 */
export function ReferenceComparison({
  comparison,
  pending = false,
}: ReferenceComparisonProps) {
  // Streaming, comparison not yet emitted → skeleton.
  if (
    (!comparison || !comparison.dimensions || comparison.dimensions.length === 0) &&
    pending
  ) {
    return (
      <section className={styles.section} id="comparison">
        <Head label="REFERENCE COMPARISON" title="Pattern-matching against the knowledge base…" />
        <div className={styles.layout}>
          <FitRing fit={0} genreLabel="LISTENING…" />
          <div className={styles.dimensions}>
            {[0, 1, 2, 3, 4, 5].map((i) => (
              <article key={i} className={styles.dimRow}>
                <header className={styles.dimHead}>
                  <span
                    className="qs-skeleton"
                    style={{ width: 140, height: 16 }}
                    aria-hidden="true"
                  />
                  <span
                    className="qs-skeleton"
                    style={{ width: 80, height: 18, borderRadius: 999 }}
                    aria-hidden="true"
                  />
                </header>
                <span
                  className="qs-skeleton"
                  style={{ height: 24, width: '100%', borderRadius: 999 }}
                  aria-hidden="true"
                />
                <span
                  className="qs-skeleton"
                  style={{ height: 12, width: '85%' }}
                  aria-hidden="true"
                />
              </article>
            ))}
          </div>
        </div>
      </section>
    );
  }

  if (!comparison || !comparison.dimensions || comparison.dimensions.length === 0) {
    return (
      <section className={styles.section} id="comparison">
        <Head label="REFERENCE COMPARISON" title="Not enough data to compare." />
        <p className={styles.empty}>
          The 19-genre knowledge base couldn&apos;t produce a meaningful comparison
          for this upload (low-sample genre or skipped dimensions). Try a different
          .als or audio render.
        </p>
      </section>
    );
  }

  const fit = Math.round(comparison.overall_genre_fit);
  const genreLabel = formatGenre(comparison.detected_genre);

  return (
    <section className={styles.section} id="comparison">
      <Head
        label="REFERENCE COMPARISON"
        title={`Versus the ${genreLabel.toLowerCase()} signature.`}
      />

      <div className={styles.layout}>
        <FitRing fit={fit} genreLabel={genreLabel} />

        <div className={styles.dimensions}>
          {comparison.dimensions.map((d) => (
            <DimensionRow key={d.dimension_key} dim={d} />
          ))}
        </div>
      </div>

      {comparison.kb_low_sample ? (
        <div className={styles.lowSampleNote}>
          The knowledge base has a small sample of <strong>{genreLabel}</strong>{' '}
          tracks. Comparison is directional, not statistical.
        </div>
      ) : null}

      <div className={styles.lists}>
        {comparison.growth_opportunities && comparison.growth_opportunities.length > 0 ? (
          <ProseBlock
            accent="amber"
            label="GROWTH OPPORTUNITIES"
            items={comparison.growth_opportunities}
          />
        ) : null}
      </div>
    </section>
  );
}

function FitRing({ fit, genreLabel }: { fit: number; genreLabel: string }) {
  // SVG arc — we use a circle with stroke-dasharray sized so the
  // visible portion equals the fit %. circumference = 2πr ≈ 502 at
  // r=80. Half-circle "donut" feel works well in this slot.
  const radius = 80;
  const circ = 2 * Math.PI * radius;
  const filled = Math.max(0, Math.min(1, fit / 100)) * circ;

  return (
    <div className={styles.ringWrap}>
      <svg viewBox="0 0 200 200" className={styles.ringSvg}>
        <circle
          cx="100"
          cy="100"
          r={radius}
          fill="none"
          stroke="var(--border-medium)"
          strokeWidth="6"
          className={styles.ringBg}
        />
        <circle
          cx="100"
          cy="100"
          r={radius}
          fill="none"
          stroke="url(#fitGrad)"
          strokeWidth="6"
          strokeLinecap="round"
          strokeDasharray={`${filled} ${circ}`}
          transform="rotate(-90 100 100)"
          className={styles.ringFill}
        />
        <defs>
          <linearGradient id="fitGrad" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="#00F0FF" />
            <stop offset="100%" stopColor="#9D4EDD" />
          </linearGradient>
        </defs>
      </svg>
      <div className={styles.ringContent}>
        <div className={styles.ringLabel}>GENRE FIT</div>
        <div className={styles.ringValue}>{fit}%</div>
        <div className={styles.ringGenre}>{genreLabel}</div>
      </div>
    </div>
  );
}

function DimensionRow({ dim }: { dim: ComparisonDimension }) {
  // Place a marker on a horizontal track at user_percentile. The
  // 25th/50th/75th percentile band is highlighted as the "genre norm"
  // zone. The marker sits in/below/above that band.
  const userPctClamped = Math.max(0, Math.min(100, dim.user_percentile));
  const positionClass = `position_${dim.position}` as const;

  return (
    <article className={`${styles.dimRow} ${styles[positionClass]}`}>
      <header className={styles.dimHead}>
        <div className={styles.dimName}>
          {dim.icon ? <span className={styles.dimIcon}>{dim.icon}</span> : null}
          <span>{dim.dimension_name}</span>
        </div>
        <div className={styles.dimMeta}>
          {dim.is_style_signature ? (
            <span className={styles.signatureChip}>STYLE SIGNATURE</span>
          ) : null}
          <span className={styles.positionBadge}>{POSITION_LABEL[dim.position]}</span>
        </div>
      </header>

      <div className={styles.scale} aria-hidden="true">
        {/* p25-p75 band: the genre's middle 50%. */}
        <div className={styles.normBand} />
        {/* Marker showing where the user lands. */}
        <div
          className={styles.userMarker}
          style={{ left: `${userPctClamped}%` }}
          title={`p${Math.round(userPctClamped)} percentile`}
        />
        <div className={styles.scaleTicks}>
          <span>p0</span>
          <span>p50</span>
          <span>p100</span>
        </div>
      </div>

      <p className={styles.dimInsight}>{dim.insight}</p>
      {dim.actionable_suggestion ? (
        <p className={styles.dimSuggestion}>
          <span className={styles.suggLabel}>SUGGESTION</span> {dim.actionable_suggestion}
        </p>
      ) : null}
    </article>
  );
}

// ── shared helpers ─────────────────────────────────────────────────────

function ProseBlock({
  accent,
  label,
  items,
}: {
  accent: 'cyan' | 'violet' | 'pink' | 'mint' | 'amber';
  label: string;
  items: string[];
}) {
  return (
    <div className={`${styles.proseCard} ${styles[`accent_${accent}`]}`}>
      <div className={styles.proseLabel}>{label}</div>
      <ul className={styles.proseList}>
        {items.map((it, i) => (
          <li key={i}>{it}</li>
        ))}
      </ul>
    </div>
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

function formatGenre(g: string | null | undefined): string {
  if (!g) return 'UNCLASSIFIED';
  return g.replace(/_/g, ' ').toUpperCase();
}
