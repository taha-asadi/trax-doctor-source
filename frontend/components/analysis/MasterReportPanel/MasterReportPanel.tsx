import type {
  MasterActionableItem,
  MasterChecklistItem,
  MasterCharacter,
  MasterDeliveryRequirements,
  MasterPlatformResult,
  MasterReport,
  MasterStreamingCompatibility,
  MasterTonalBalance,
} from '@/lib/api/types';

import styles from './MasterReportPanel.module.css';

interface MasterReportPanelProps {
  report: MasterReport | null;
}

const PLATFORM_LABELS: Record<keyof Omit<MasterStreamingCompatibility, 'overall_best_fit' | 'insights' | 'suggestions'>, string> = {
  spotify_compatible: 'Spotify',
  apple_music_compatible: 'Apple Music',
  youtube_compatible: 'YouTube',
  tidal_compatible: 'Tidal',
  soundcloud_compatible: 'SoundCloud',
};

export function MasterReportPanel({ report }: MasterReportPanelProps) {
  if (!report) {
    return (
      <section className={styles.section} id="master-report">
        <Head label="MASTERING REPORT" title="No audio samples on this upload." />
        <div className={styles.empty}>
          Streaming-platform compatibility, tonal balance vs. reference curves,
          and master-readiness checks need the rendered audio. Upload a{' '}
          <code>.wav</code>, <code>.mp3</code>, or <code>.flac</code> bounce to
          see them.
        </div>
      </section>
    );
  }

  return (
    <section className={styles.section} id="master-report">
      <Head
        label="MASTERING REPORT"
        title="Streaming readiness."
        rightSlot={
          <ScorePill
            label="MASTER READINESS"
            value={Math.round(report.overall_master_readiness)}
          />
        }
      />

      <StreamingBlock compat={report.streaming_compatibility} />
      <div className={styles.row}>
        <CharacterBlock character={report.master_character} />
        <DeliveryBlock delivery={report.delivery_requirements} />
      </div>
      <ChecklistBlock items={report.pre_master_checklist} />
      <TonalBlock tonal={report.tonal_balance} />
      <ActionableBlock items={report.actionable_items} />
    </section>
  );
}

// ── Sub-blocks ─────────────────────────────────────────────────────────

function StreamingBlock({ compat }: { compat: MasterStreamingCompatibility }) {
  const rows = (Object.keys(PLATFORM_LABELS) as (keyof typeof PLATFORM_LABELS)[]).map(
    (key) => ({ key, label: PLATFORM_LABELS[key], data: compat[key] }),
  );

  return (
    <div className={styles.card}>
      <div className={styles.cardHead}>
        <h3>Streaming compatibility</h3>
        <span className={styles.bestFit}>
          BEST FIT · <strong>{compat.overall_best_fit}</strong>
        </span>
      </div>
      <ul className={styles.platformList}>
        {rows.map((r) => (
          <PlatformRow key={r.key} label={r.label} data={r.data} />
        ))}
      </ul>
      <Insights items={compat.insights} />
      <Suggestions items={compat.suggestions} />
    </div>
  );
}

function PlatformRow({ label, data }: { label: string; data: MasterPlatformResult }) {
  const compatClass = data.is_compatible ? styles.platformOk : styles.platformWarn;
  return (
    <li className={`${styles.platformRow} ${compatClass}`}>
      <div className={styles.platformLeft}>
        <span className={styles.platformName}>{label}</span>
        <span className={styles.platformStatus}>
          {data.is_compatible ? 'COMPATIBLE' : 'NEEDS CHANGE'}
        </span>
      </div>
      <div className={styles.platformMetrics}>
        <span>
          <span className={styles.metricLabel}>Target</span>
          <span className={styles.metricValue}>{data.target_lufs.toFixed(1)} LUFS</span>
        </span>
        <span>
          <span className={styles.metricLabel}>Current</span>
          <span className={styles.metricValue}>{data.current_lufs.toFixed(1)} LUFS</span>
        </span>
        <span>
          <span className={styles.metricLabel}>Δ</span>
          <span className={styles.metricValue}>
            {data.delta_lu >= 0 ? '+' : ''}
            {data.delta_lu.toFixed(1)} LU
          </span>
        </span>
      </div>
      <p className={styles.platformReco}>{data.recommendation}</p>
    </li>
  );
}

function CharacterBlock({ character }: { character: MasterCharacter }) {
  const fields: { label: string; value: number; max?: number }[] = [
    { label: 'Perceived loudness', value: character.perceived_loudness },
    { label: 'Dynamic density', value: character.dynamic_density },
    { label: 'Transient preservation', value: character.transient_preservation },
    { label: 'Bass extension', value: character.bass_extension },
    { label: 'High-air', value: character.high_air },
    { label: 'Genre match', value: character.estimated_genre_match },
  ];

  return (
    <div className={styles.card}>
      <div className={styles.cardHead}>
        <h3>Master character</h3>
        <span className={styles.descriptiveTag}>{character.descriptive_character}</span>
      </div>
      <ul className={styles.characterList}>
        {fields.map((f) => (
          <li key={f.label} className={styles.characterRow}>
            <span className={styles.characterLabel}>{f.label}</span>
            <div className={styles.characterBar}>
              <div
                className={styles.characterBarFill}
                style={{ width: `${Math.max(0, Math.min(100, f.value))}%` }}
              />
            </div>
            <span className={styles.characterValue}>{Math.round(f.value)}</span>
          </li>
        ))}
      </ul>
      <Insights items={character.insights} />
      <Suggestions items={character.suggestions} />
    </div>
  );
}

function DeliveryBlock({ delivery }: { delivery: MasterDeliveryRequirements }) {
  const checks: { label: string; ok: boolean | null; value: string }[] = [
    {
      label: 'Sample rate',
      ok: delivery.sample_rate_ok,
      value: `${delivery.sample_rate} Hz`,
    },
    {
      label: 'Bit depth',
      ok: delivery.bit_depth_ok,
      value: delivery.bit_depth != null ? `${delivery.bit_depth}-bit` : '—',
    },
    {
      label: 'Format',
      ok: delivery.file_format_appropriate,
      value: delivery.file_format,
    },
    {
      label: 'Embedded metadata',
      ok: delivery.embedded_metadata_present,
      value: delivery.embedded_metadata_present ? 'Present' : 'Missing',
    },
    {
      label: 'ISRC',
      ok: delivery.isrc_present,
      value: delivery.isrc_present ? 'Present' : 'Missing',
    },
  ];

  return (
    <div className={styles.card}>
      <div className={styles.cardHead}>
        <h3>Delivery requirements</h3>
      </div>
      <ul className={styles.deliveryList}>
        {checks.map((c) => (
          <li key={c.label} className={styles.deliveryRow}>
            <span className={styles.deliveryLabel}>{c.label}</span>
            <span className={styles.deliveryValue}>{c.value}</span>
            <span
              className={`${styles.deliveryStatus} ${
                c.ok === true
                  ? styles.statusOk
                  : c.ok === false
                    ? styles.statusBad
                    : styles.statusUnknown
              }`}
              aria-hidden="true"
            >
              {c.ok === true ? '✓' : c.ok === false ? '!' : '–'}
            </span>
          </li>
        ))}
      </ul>
      <Suggestions items={delivery.suggestions} />
    </div>
  );
}

function ChecklistBlock({ items }: { items: MasterChecklistItem[] }) {
  if (!items || items.length === 0) return null;
  return (
    <div className={styles.checklistCard}>
      <h3 className={styles.cardSubhead}>Pre-master checklist</h3>
      <ul className={styles.checklist}>
        {items.map((item, i) => (
          <li key={i} className={`${styles.checkItem} ${styles[`status_${item.status}`]}`}>
            <span className={styles.checkBadge}>{item.status.toUpperCase()}</span>
            <div className={styles.checkBody}>
              <div className={styles.checkRequirement}>{item.requirement}</div>
              <div className={styles.checkState}>Current: {item.current_state}</div>
              {item.action_needed ? (
                <div className={styles.checkAction}>Action: {item.action_needed}</div>
              ) : null}
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}

function TonalBlock({ tonal }: { tonal: MasterTonalBalance }) {
  // Show the genre-typical delta — that's the most actionable view.
  // Sort entries by absolute value so the biggest deviations surface.
  const entries = Object.entries(tonal.delta_from_genre_typical ?? {})
    .map(([band, db]) => ({ band, db }))
    .sort((a, b) => Math.abs(b.db) - Math.abs(a.db));

  return (
    <div className={styles.card}>
      <div className={styles.cardHead}>
        <h3>Tonal balance</h3>
        <span
          className={`${styles.metaTag} ${
            tonal.is_translation_friendly ? styles.tagOk : styles.tagWarn
          }`}
        >
          {tonal.is_translation_friendly ? 'TRANSLATES WELL' : 'TRANSLATION RISK'}
        </span>
      </div>
      <div className={styles.tonalReference}>
        Reference curve: <strong>{tonal.reference_curve}</strong> · Translation
        score:{' '}
        <strong>{Math.round(tonal.estimated_translation_score)}/100</strong>
      </div>
      {entries.length > 0 ? (
        <div className={styles.tonalDeltas}>
          <div className={styles.tonalSubLabel}>Δ vs genre-typical master (dB)</div>
          <ul className={styles.tonalDeltaList}>
            {entries.map((e) => (
              <li key={e.band} className={styles.tonalDeltaRow}>
                <span className={styles.tonalBand}>{prettyBand(e.band)}</span>
                <div className={styles.tonalDeltaBar}>
                  <div
                    className={styles.tonalDeltaFill}
                    style={{
                      width: `${Math.min(100, Math.abs(e.db) * 10)}%`,
                      marginLeft: e.db < 0 ? 'auto' : 0,
                      background:
                        Math.abs(e.db) >= 3
                          ? 'var(--pink)'
                          : Math.abs(e.db) >= 1.5
                            ? 'var(--amber)'
                            : 'var(--mint)',
                    }}
                  />
                </div>
                <span className={styles.tonalDeltaValue}>
                  {e.db >= 0 ? '+' : ''}
                  {e.db.toFixed(1)} dB
                </span>
              </li>
            ))}
          </ul>
        </div>
      ) : null}
      <Insights items={tonal.insights} />
      <Suggestions items={tonal.suggestions} />
    </div>
  );
}

function ActionableBlock({ items }: { items: MasterActionableItem[] }) {
  if (!items || items.length === 0) return null;
  return (
    <div className={styles.actionableCard}>
      <h3 className={styles.cardSubhead}>Mastering actions</h3>
      <ul className={styles.actionableList}>
        {items.map((a, i) => (
          <li key={i} className={`${styles.actionableItem} ${styles[`severity_${a.severity}`]}`}>
            <span className={styles.severity}>{a.severity.toUpperCase()}</span>
            <div className={styles.actionableBody}>
              <div className={styles.actionableHeadline}>
                <strong>{a.category}:</strong> {a.issue}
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

function prettyBand(b: string): string {
  return b.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase());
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
      <div className={styles.scorePillValue}>
        {value}
        <span className={styles.scorePillMax}>/100</span>
      </div>
    </div>
  );
}
