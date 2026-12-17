import { ScoreOrb } from '@/components/analysis/ScoreOrb/ScoreOrb';
import type { ProjectScores } from '@/lib/api/types';

import styles from './DashboardHero.module.css';

interface DashboardHeroProps {
  scores: ProjectScores | null;
  /** Detected genre key (e.g. "progressive_trance"). */
  detectedGenre: string | null;
  /** Genre-fit percentage from the comparison engine, when available. */
  genreFitPct?: number | null;
  /** Audio-source banner appears when the analysis came from .wav/.mp3 etc. */
  analysisSource: 'als' | 'audio' | null;
  /** Live-streaming flag — when true and scores are null, render the
   *  skeleton hero (ScoreOrb with no fill + shimmer copy). */
  pending?: boolean;
}

/**
 * Map total score to a one-line verdict. Bands picked to match the
 * spirit of the mockup's "strong with refinements" line without
 * over-grading. Phase 7 polish can tune the copy and breakpoints.
 */
function verdictForScore(score: number): string {
  if (score >= 85) return 'Release-ready';
  if (score >= 75) return 'Strong with refinements';
  if (score >= 65) return 'Promising direction';
  if (score >= 50) return 'Needs polish';
  return 'Early draft';
}

function formatGenre(genre: string | null): string {
  if (!genre) return 'UNCLASSIFIED';
  return genre.replace(/_/g, ' ').toUpperCase();
}

/**
 * Hero section of the analysis dashboard. Three modes:
 *   - scores present  → full ScoreOrb + verdict + meta (the dashboard hero)
 *   - scores null, pending → skeleton hero (live-streaming dashboard)
 *   - scores null, !pending → returns null (audio-path analyses)
 */
export function DashboardHero({
  scores,
  detectedGenre,
  genreFitPct,
  analysisSource,
  pending = false,
}: DashboardHeroProps) {
  // Audio-path analyses ship scores=null permanently — return nothing
  // so the audio dashboard relies on mix/master + comparison instead.
  if (!scores && !pending) {
    return null;
  }

  // Pending skeleton — scores haven't landed yet. Mock total=0 with
  // no rotation so the ScoreOrb sits there inert.
  if (!scores && pending) {
    return (
      <section className={styles.hero} aria-label="Overall track score (streaming)">
        <div className={styles.orbWrap}>
          <ScoreOrb
            score={0}
            maxScore={100}
            genre={detectedGenre ? formatGenre(detectedGenre) : 'LISTENING…'}
            verdict="Doctor is listening"
            size={320}
            rotating={false}
          />
        </div>
        <div className={styles.summary}>
          <div className={styles.eyebrow}>
            TRAX DOCTOR ASSESSMENT
            {analysisSource === 'audio' ? (
              <span className={styles.audioPill}>audio pipeline</span>
            ) : null}
          </div>
          <h2 className={styles.headline}>
            <span className="qs-skeleton" style={{ width: 240, height: 36 }} />
            <br />
            <span className="qs-skeleton" style={{ width: 180, height: 28, marginTop: 6 }} />
          </h2>
          <dl className={styles.metaList}>
            <div className={styles.metaItem}>
              <dt>Detected genre</dt>
              <dd>
                {detectedGenre ? (
                  formatGenre(detectedGenre)
                ) : (
                  <span className="qs-skeleton" style={{ width: 160, height: 18 }} />
                )}
              </dd>
            </div>
            <div className={styles.metaItem}>
              <dt>Genre fit</dt>
              <dd>
                <span className="qs-skeleton" style={{ width: 56, height: 18 }} />
              </dd>
            </div>
            <div className={styles.metaItem}>
              <dt>Complexity</dt>
              <dd>
                <span className="qs-skeleton" style={{ width: 120, height: 18 }} />
              </dd>
            </div>
          </dl>
          <p className={styles.note}>
            Six dimensions below will populate as soon as the scorer finishes.
            Diagnosis follows.
          </p>
        </div>
      </section>
    );
  }

  // Populated hero — scores are non-null here.
  const total = Math.round(scores!.total);
  const verdict = verdictForScore(total);
  const genreLabel = formatGenre(detectedGenre);

  return (
    <section className={styles.hero} aria-label="Overall track score">
      <div className={styles.orbWrap}>
        <ScoreOrb
          score={total}
          maxScore={100}
          genre={genreLabel}
          verdict={verdict}
          size={320}
          rotating
        />
      </div>

      <div className={styles.summary}>
        <div className={styles.eyebrow}>
          TRAX DOCTOR ASSESSMENT
          {analysisSource === 'audio' ? (
            <span className={styles.audioPill}>audio pipeline</span>
          ) : null}
        </div>
        <h2 className={styles.headline}>
          {verdict}.<br />
          <em>Score {total}/100</em> overall.
        </h2>
        <dl className={styles.metaList}>
          <div className={styles.metaItem}>
            <dt>Detected genre</dt>
            <dd>{genreLabel}</dd>
          </div>
          {typeof genreFitPct === 'number' ? (
            <div className={styles.metaItem}>
              <dt>Genre fit</dt>
              <dd>{Math.round(genreFitPct)}%</dd>
            </div>
          ) : null}
          <div className={styles.metaItem}>
            <dt>Complexity</dt>
            <dd>
              {Math.round(scores!.complexity)}/100 ·{' '}
              <span className={styles.complexityState}>{scores!.complexity_state}</span>
            </dd>
          </div>
        </dl>
        <p className={styles.note}>
          Six dimensions below break down what the doctor heard. Hover a card to see what
          each one measures.
        </p>
      </div>
    </section>
  );
}
