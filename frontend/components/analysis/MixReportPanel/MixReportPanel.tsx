import type {
  MixActionableItem,
  MixDynamics,
  MixFrequencyBalance,
  MixHeadroom,
  MixMaskingIssue,
  MixReport,
  MixStereoField,
} from '@/lib/api/types';

import styles from './MixReportPanel.module.css';

interface MixReportPanelProps {
  report: MixReport | null;
}

/**
 * Phase 2B Mix Report rendered as a multi-card panel. ALS uploads
 * don't have audio bytes attached so report is null there; the panel
 * shows an upsell-style explainer in that case so producers know they
 * can get this view by uploading a WAV.
 */
export function MixReportPanel({ report }: MixReportPanelProps) {
  if (!report) {
    return (
      <section className={styles.section} id="mix-report">
        <Head label="MIX REPORT" title="No audio samples on this upload." />
        <div className={styles.empty}>
          The mix analysis (LUFS, crest factor, frequency balance, stereo
          field, headroom) runs on the audio render of your track. Upload a
          <code>.wav</code>, <code>.mp3</code>, or <code>.flac</code> bounce of
          this project to see it.
        </div>
      </section>
    );
  }

  return (
    <section className={styles.section} id="mix-report">
      <Head
        label="MIX REPORT"
        title="The technical readout."
        rightSlot={
          <ScorePill label="MIX QUALITY" value={Math.round(report.overall_mix_quality)} />
        }
      />

      <div className={styles.grid}>
        <FrequencyBlock balance={report.frequency_balance} />
        <DynamicsBlock dyn={report.dynamic_range} />
        <StereoBlock stereo={report.stereo_field} />
        <HeadroomBlock head={report.headroom} />
      </div>

      <MaskingBlock issues={report.masking_issues} />
      <ActionableBlock items={report.actionable_items} />
    </section>
  );
}

// ── Sub-blocks ─────────────────────────────────────────────────────────

function FrequencyBlock({ balance }: { balance: MixFrequencyBalance }) {
  const bands: { label: string; key: keyof MixFrequencyBalance }[] = [
    { label: 'Bass', key: 'bass_balance' },
    { label: 'Low-mid', key: 'low_mid_balance' },
    { label: 'Mid', key: 'mid_balance' },
    { label: 'High-mid', key: 'high_mid_balance' },
    { label: 'Treble', key: 'treble_balance' },
  ];

  return (
    <div className={styles.card}>
      <div className={styles.cardHead}>
        <h3>Frequency balance</h3>
        <span className={`${styles.tilt} ${styles[`tilt_${balance.overall_tilt}`]}`}>
          {balance.overall_tilt.toUpperCase()}
        </span>
      </div>
      <dl className={styles.bandList}>
        {bands.map((b) => (
          <div key={b.key} className={styles.bandRow}>
            <dt>{b.label}</dt>
            <dd>{balance[b.key] as string}</dd>
          </div>
        ))}
      </dl>
      <Insights items={balance.insights} />
      <Suggestions items={balance.suggestions} />
    </div>
  );
}

function DynamicsBlock({ dyn }: { dyn: MixDynamics }) {
  return (
    <div className={styles.card}>
      <div className={styles.cardHead}>
        <h3>Dynamic range</h3>
        <span className={styles.metaTag}>
          {dyn.is_over_compressed
            ? 'OVER-COMPRESSED'
            : dyn.is_under_compressed
              ? 'UNDER-COMPRESSED'
              : 'BALANCED'}
        </span>
      </div>
      <dl className={styles.bandList}>
        <div className={styles.bandRow}>
          <dt>Crest factor</dt>
          <dd>{dyn.crest_factor.toFixed(1)} dB</dd>
        </div>
        <div className={styles.bandRow}>
          <dt>Loudness range (LRA)</dt>
          <dd>{dyn.loudness_range_lu.toFixed(1)} LU</dd>
        </div>
        <div className={styles.bandRow}>
          <dt>Drum punch</dt>
          <dd>{Math.round(dyn.drum_punch_score)}/100</dd>
        </div>
        <div className={styles.bandRow}>
          <dt>Sustain : transient</dt>
          <dd>{dyn.sustained_vs_transient_ratio.toFixed(2)}</dd>
        </div>
      </dl>
      <Insights items={dyn.insights} />
      <Suggestions items={dyn.suggestions} />
    </div>
  );
}

function StereoBlock({ stereo }: { stereo: MixStereoField }) {
  return (
    <div className={styles.card}>
      <div className={styles.cardHead}>
        <h3>Stereo field</h3>
        <span className={styles.metaTag}>
          {stereo.is_bass_too_wide
            ? 'BASS TOO WIDE'
            : stereo.is_high_too_narrow
              ? 'HIGHS NARROW'
              : 'OK'}
        </span>
      </div>
      <dl className={styles.bandList}>
        <div className={styles.bandRow}>
          <dt>Low width</dt>
          <dd>{stereo.width_at_low.toFixed(2)}</dd>
        </div>
        <div className={styles.bandRow}>
          <dt>Mid width</dt>
          <dd>{stereo.width_at_mid.toFixed(2)}</dd>
        </div>
        <div className={styles.bandRow}>
          <dt>High width</dt>
          <dd>{stereo.width_at_high.toFixed(2)}</dd>
        </div>
        <div className={styles.bandRow}>
          <dt>Mono compat.</dt>
          <dd>{Math.round(stereo.mono_compatibility)}%</dd>
        </div>
        <div className={styles.bandRow}>
          <dt>Phase correlation</dt>
          <dd>{stereo.phase_correlation.toFixed(2)}</dd>
        </div>
      </dl>
      <Insights items={stereo.insights} />
      <Suggestions items={stereo.suggestions} />
    </div>
  );
}

function HeadroomBlock({ head }: { head: MixHeadroom }) {
  return (
    <div className={styles.card}>
      <div className={styles.cardHead}>
        <h3>Headroom</h3>
        <span
          className={`${styles.metaTag} ${head.is_ready_for_mastering ? styles.tagOk : styles.tagWarn}`}
        >
          {head.is_ready_for_mastering ? 'MASTER-READY' : 'NEEDS PREP'}
        </span>
      </div>
      <dl className={styles.bandList}>
        <div className={styles.bandRow}>
          <dt>Peak</dt>
          <dd>{head.peak_db.toFixed(1)} dB</dd>
        </div>
        <div className={styles.bandRow}>
          <dt>RMS</dt>
          <dd>{head.rms_db.toFixed(1)} dB</dd>
        </div>
        <div className={styles.bandRow}>
          <dt>Headroom</dt>
          <dd>{head.headroom_db.toFixed(1)} dB</dd>
        </div>
        <div className={styles.bandRow}>
          <dt>Suggested pre-master gain</dt>
          <dd>
            {head.suggested_pre_master_gain >= 0 ? '+' : ''}
            {head.suggested_pre_master_gain.toFixed(1)} dB
          </dd>
        </div>
        {head.clipping_detected ? (
          <div className={styles.alert}>Clipping detected — pull peaks down before bouncing.</div>
        ) : null}
        {head.intersample_peaks_detected ? (
          <div className={styles.alert}>
            Inter-sample peaks detected — engage a true-peak limiter.
          </div>
        ) : null}
      </dl>
      <Insights items={head.insights} />
      <Suggestions items={head.suggestions} />
    </div>
  );
}

function MaskingBlock({ issues }: { issues: MixMaskingIssue[] }) {
  if (!issues || issues.length === 0) return null;
  return (
    <div className={styles.maskingCard}>
      <h3 className={styles.cardSubhead}>Masking issues</h3>
      <ul className={styles.maskingList}>
        {issues.map((m, i) => (
          <li key={i} className={`${styles.maskingItem} ${styles[`severity_${m.severity}`]}`}>
            <span className={styles.severity}>{m.severity.toUpperCase()}</span>
            <div className={styles.maskingBody}>
              <div className={styles.maskingHeadline}>
                <strong>{m.masked_element}</strong> masked by{' '}
                <strong>{m.masking_element}</strong>
                <span className={styles.freqRange}>
                  · {m.frequency_range_hz[0]}–{m.frequency_range_hz[1]} Hz
                </span>
              </div>
              <p className={styles.maskingSuggestion}>{m.suggestion}</p>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}

function ActionableBlock({ items }: { items: MixActionableItem[] }) {
  if (!items || items.length === 0) return null;
  return (
    <div className={styles.actionableCard}>
      <h3 className={styles.cardSubhead}>Mix actions</h3>
      <ul className={styles.actionableList}>
        {items.map((a, i) => (
          <li key={i} className={`${styles.actionableItem} ${styles[`severity_${a.severity}`]}`}>
            <span className={styles.severity}>{a.severity.toUpperCase()}</span>
            <div className={styles.actionableBody}>
              <div className={styles.actionableHeadline}>
                <strong>{categoryLabel(a.category)}:</strong> {a.issue}
              </div>
              <p className={styles.actionableSuggestion}>{a.suggestion}</p>
              {a.target_value ? (
                <div className={styles.targetValue}>Target: {a.target_value}</div>
              ) : null}
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}

// ── helpers ───────────────────────────────────────────────────────────

function categoryLabel(c: MixActionableItem['category']): string {
  switch (c) {
    case 'frequency':
      return 'Frequency';
    case 'dynamics':
      return 'Dynamics';
    case 'stereo':
      return 'Stereo';
    case 'headroom':
      return 'Headroom';
    case 'masking':
      return 'Masking';
    default:
      return c;
  }
}

function Insights({ items }: { items: string[] }) {
  if (!items || items.length === 0) return null;
  return (
    <div className={styles.proseBlock}>
      <div className={styles.proseLabel}>WHAT&apos;S HAPPENING</div>
      <ul className={styles.proseList}>
        {items.map((it, i) => (
          <li key={i}>{it}</li>
        ))}
      </ul>
    </div>
  );
}

function Suggestions({ items }: { items: string[] }) {
  if (!items || items.length === 0) return null;
  return (
    <div className={styles.proseBlock}>
      <div className={styles.proseLabelAccent}>SUGGESTED MOVES</div>
      <ul className={styles.proseList}>
        {items.map((it, i) => (
          <li key={i}>{it}</li>
        ))}
      </ul>
    </div>
  );
}

function Head({
  label,
  title,
  rightSlot,
}: {
  label: string;
  title: string;
  rightSlot?: React.ReactNode;
}) {
  return (
    <header className={styles.head}>
      <div>
        <div className={styles.headLabel}>{label}</div>
        <h2 className={styles.headTitle}>{title}</h2>
      </div>
      {rightSlot}
    </header>
  );
}

function ScorePill({ label, value }: { label: string; value: number }) {
  return (
    <div className={styles.scorePill}>
      <div className={styles.scorePillLabel}>{label}</div>
      <div className={styles.scorePillValue}>{value}<span className={styles.scorePillMax}>/100</span></div>
    </div>
  );
}
