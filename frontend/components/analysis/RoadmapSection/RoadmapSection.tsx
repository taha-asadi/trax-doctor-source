'use client';

import { useState } from 'react';

import type {
  RoadmapAction,
  RoadmapCategory,
  RoadmapImpact,
} from '@/lib/api/types';

import styles from './RoadmapSection.module.css';

interface RoadmapSectionProps {
  actions: RoadmapAction[] | null;
  /** Streaming flag. When true + actions null, render skeleton cards
   *  and a "Doctor is consulting…" header instead of the empty state. */
  pending?: boolean;
}

/**
 * "What to do next" — the prioritised action plan from the LLM
 * diagnosis pass. Each card is collapsible: title + meta visible by
 * default, the full why/how/before-after detail expands on click.
 *
 * Severity rotation: impact='critical' renders pink, 'high' amber,
 * 'medium' cyan, 'low' mint. Colors here ARE semantic (unlike the
 * dimension grid) — they map to urgency.
 */
export function RoadmapSection({ actions, pending = false }: RoadmapSectionProps) {
  // Skeleton only when the action_plan event hasn't arrived yet
  // (actions === null). An empty array means the event landed but
  // Claude returned no actions — that's a distinct state and should
  // render the empty card, not eternal shimmer. Earlier bug: this
  // check used `actions.length === 0`, which collapsed null + []
  // into the same branch and left the skeleton stuck on streams
  // where Claude returned an empty plan.
  if (actions === null && pending) {
    return (
      <section className={styles.section} id="roadmap">
        <SectionHead label="ROADMAP" title="Doctor is writing your prescription…" />
        <ul className={styles.list}>
          {[0, 1, 2, 3].map((i) => (
            <li key={i} className={styles.card}>
              <div className={styles.cardHead}>
                <span
                  className="qs-skeleton"
                  style={{ width: 36, height: 36, borderRadius: '50%' }}
                  aria-hidden="true"
                />
                <div className={styles.cardHeadMain}>
                  <span
                    className="qs-skeleton"
                    style={{ width: '60%', height: 17 }}
                    aria-hidden="true"
                  />
                  <div style={{ marginTop: 8, display: 'flex', gap: 8 }}>
                    <span
                      className="qs-skeleton"
                      style={{ width: 70, height: 11 }}
                      aria-hidden="true"
                    />
                    <span
                      className="qs-skeleton"
                      style={{ width: 50, height: 11 }}
                      aria-hidden="true"
                    />
                  </div>
                </div>
              </div>
            </li>
          ))}
        </ul>
      </section>
    );
  }

  if (!actions || actions.length === 0) {
    return (
      <section className={styles.section} id="roadmap">
        <SectionHead label="ROADMAP" title="No actions queued." />
        <p className={styles.empty}>
          The doctor didn&apos;t prescribe anything this round — your track is in
          solid shape, or the analysis pipeline didn&apos;t produce a roadmap (audio
          uploads currently skip the diagnosis pass).
        </p>
      </section>
    );
  }

  // Sort by priority ascending — 1 is highest. The LLM emits priorities
  // 1..N already sorted, but defensive sort keeps the UI stable.
  const sorted = [...actions].sort((a, b) => (a.priority ?? 99) - (b.priority ?? 99));
  const totalDelta = sorted.reduce(
    (acc, a) => acc + (a.projected_score_delta ?? 0),
    0,
  );

  return (
    <section className={styles.section} id="roadmap">
      <SectionHead
        label="ROADMAP"
        title={`${sorted.length} prescribed action${sorted.length === 1 ? '' : 's'}.`}
        rightSlot={
          totalDelta > 0 ? (
            <div className={styles.totalDelta}>
              <span className={styles.totalDeltaLabel}>POTENTIAL UPLIFT</span>
              <span className={styles.totalDeltaValue}>+{Math.round(totalDelta)}</span>
            </div>
          ) : null
        }
      />
      <ul className={styles.list}>
        {sorted.map((action, i) => (
          <RoadmapCard key={`${action.priority}-${i}`} action={action} index={i} />
        ))}
      </ul>
    </section>
  );
}

interface RoadmapCardProps {
  action: RoadmapAction;
  index: number;
}

export function RoadmapCard({ action, index }: RoadmapCardProps) {
  const [open, setOpen] = useState(index === 0);

  const impactClass = `impact_${action.impact}` as const;

  return (
    <li className={`${styles.card} ${styles[impactClass]}`}>
      <button
        type="button"
        className={styles.cardHead}
        onClick={() => setOpen((s) => !s)}
        aria-expanded={open}
      >
        <div className={styles.priorityChip}>
          <span className={styles.priorityNum}>{action.priority}</span>
        </div>
        <div className={styles.cardHeadMain}>
          <div className={styles.titleRow}>
            <h3 className={styles.title}>{action.title}</h3>
            <span className={styles.impactBadge}>{action.impact}</span>
          </div>
          <div className={styles.metaRow}>
            <span className={styles.metaItem}>{categoryLabel(action.category)}</span>
            <span className={styles.metaDot} aria-hidden="true">·</span>
            <span className={styles.metaItem}>{action.time_estimate}</span>
            {action.projected_score_delta != null ? (
              <>
                <span className={styles.metaDot} aria-hidden="true">·</span>
                <span className={styles.scoreDelta}>
                  +{action.projected_score_delta} projected
                </span>
              </>
            ) : null}
          </div>
        </div>
        <span className={`${styles.chev} ${open ? styles.chevOpen : ''}`} aria-hidden="true">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <polyline points="6 9 12 15 18 9" />
          </svg>
        </span>
      </button>

      {open ? (
        <div className={styles.body}>
          <div className={styles.bodyBlock}>
            <div className={styles.bodyLabel}>WHY</div>
            <p className={styles.bodyText}>{action.why}</p>
          </div>
          <div className={styles.bodyBlock}>
            <div className={styles.bodyLabel}>HOW</div>
            <p className={styles.bodyText}>{action.how}</p>
          </div>
          {action.before_after ? (
            <div className={styles.bodyBlock}>
              <div className={styles.bodyLabel}>BEFORE → AFTER</div>
              <p className={styles.bodyText}>{action.before_after}</p>
            </div>
          ) : null}
          {action.tracks_affected && action.tracks_affected.length > 0 ? (
            <div className={styles.bodyBlock}>
              <div className={styles.bodyLabel}>AFFECTED TRACKS</div>
              <div className={styles.trackList}>
                {action.tracks_affected.map((t) => (
                  <span key={t} className={styles.trackChip}>
                    {t}
                  </span>
                ))}
              </div>
            </div>
          ) : null}
          {action.generatable_assets && action.generatable_assets.length > 0 ? (
            <div className={styles.bodyBlock}>
              <div className={styles.bodyLabel}>GENERATABLE ASSETS · PRO</div>
              <div className={styles.assetList}>
                {action.generatable_assets.map((asset, i) => (
                  <div key={i} className={styles.assetChip}>
                    <span className={styles.lockIcon} aria-hidden="true">
                      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                        <rect x="3" y="11" width="18" height="11" rx="2" />
                        <path d="M7 11V7a5 5 0 0 1 10 0v4" />
                      </svg>
                    </span>
                    {assetLabel(asset.type)}
                  </div>
                ))}
              </div>
              <p className={styles.assetNote}>
                MIDI generation lands with the Pro tier in Phase 5.
              </p>
            </div>
          ) : null}
          {action.confidence === 'worth_checking' ? (
            <div className={styles.confidenceNote}>
              The doctor flagged this as <strong>worth checking</strong> — apply
              taste, not blind compliance.
            </div>
          ) : null}
        </div>
      ) : null}
    </li>
  );
}

function categoryLabel(c: RoadmapCategory): string {
  switch (c) {
    case 'mix':
      return 'Mix';
    case 'musical':
      return 'Musical';
    case 'arrangement':
      return 'Arrangement';
    case 'sound_design':
      return 'Sound design';
    default:
      return c;
  }
}

function assetLabel(type: string): string {
  switch (type) {
    case 'chord':
      return 'Chord MIDI';
    case 'bass':
      return 'Bass MIDI';
    case 'melody_direction':
      return 'Melody direction';
    default:
      return type.replace(/_/g, ' ');
  }
}

interface SectionHeadProps {
  label: string;
  title: string;
  rightSlot?: React.ReactNode;
}

function SectionHead({ label, title, rightSlot }: SectionHeadProps) {
  return (
    <header className={styles.head}>
      <div>
        <div className={styles.label}>{label}</div>
        <h2 className={styles.h2}>{title}</h2>
      </div>
      {rightSlot}
    </header>
  );
}

// Help TS know impact_* and corresponding CSS classes exist.
type _ImpactKey = `impact_${RoadmapImpact}`;
