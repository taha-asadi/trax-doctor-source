import { RoadmapCard } from '@/components/analysis/RoadmapSection/RoadmapSection';
import type { DiagnosisStrength, RoadmapAction } from '@/lib/api/types';

import styles from './DoctorsPrescription.module.css';

interface DoctorsPrescriptionProps {
  /** Structured notes from the LLM diagnosis. Each item: title + detail
   *  + optional evidence_tracks (names of session tracks that prove
   *  the observation). Renders above the prescribed actions because
   *  observations build context for the actions. */
  notes: DiagnosisStrength[] | null;
  /** Prescribed actions from the LLM diagnosis. Each item: priority,
   *  impact, why/how/before-after, optional generatable assets. */
  actions: RoadmapAction[] | null;
}

/**
 * "Doctor's Prescription" — the climax section of the dashboard.
 * Combines the LLM-curated observations (notes) and prescribed actions
 * (roadmap) because both arrive in the same action_plan SSE event and
 * conceptually belong together: notes are what the doctor saw,
 * prescriptions are what the doctor wants you to do about it.
 *
 * Stacked layout (Notes → Actions) was chosen over side-by-side: each
 * sub-section has rich content (multi-paragraph notes; expandable
 * action cards) and side-by-side would feel cramped on most screens.
 */
export function DoctorsPrescription({ notes, actions }: DoctorsPrescriptionProps) {
  const notesList = notes ?? [];
  const actionsList = actions ? [...actions].sort(
    (a, b) => (a.priority ?? 99) - (b.priority ?? 99),
  ) : [];
  const totalDelta = actionsList.reduce(
    (acc, a) => acc + (a.projected_score_delta ?? 0),
    0,
  );

  if (notesList.length === 0 && actionsList.length === 0) {
    return (
      <section className={styles.section} id="prescription">
        <Head
          label="DOCTOR'S PRESCRIPTION"
          title="No prescription this round."
        />
        <p className={styles.empty}>
          The doctor didn&apos;t leave notes or prescribed actions for this
          analysis. This is normal for audio-only uploads — full LLM
          diagnosis runs on the Ableton <code>.als</code> path.
        </p>
      </section>
    );
  }

  const subtitleParts: string[] = [];
  if (notesList.length > 0) {
    subtitleParts.push(`${notesList.length} note${notesList.length === 1 ? '' : 's'}`);
  }
  if (actionsList.length > 0) {
    subtitleParts.push(
      `${actionsList.length} prescribed action${actionsList.length === 1 ? '' : 's'}`,
    );
  }
  const title = `${subtitleParts.join(' · ')}.`;

  return (
    <section className={styles.section} id="prescription">
      <Head
        label="DOCTOR'S PRESCRIPTION"
        title={title}
        rightSlot={
          totalDelta > 0 ? (
            <div className={styles.totalDelta}>
              <span className={styles.totalDeltaLabel}>POTENTIAL UPLIFT</span>
              <span className={styles.totalDeltaValue}>
                +{Math.round(totalDelta)}
              </span>
            </div>
          ) : null
        }
      />

      {notesList.length > 0 ? (
        <div className={styles.block}>
          <div className={styles.blockHead}>
            <div className={styles.blockLabel}>DOCTOR&apos;S NOTES</div>
            <div className={styles.blockSub}>
              Observations from the diagnosis pass
            </div>
          </div>
          <ul className={styles.notesList}>
            {notesList.map((note, i) => (
              <li key={i} className={styles.noteItem}>
                <div className={styles.noteTitle}>{note.title}</div>
                <p className={styles.noteDetail}>{note.detail}</p>
                {note.evidence_tracks && note.evidence_tracks.length > 0 ? (
                  <div className={styles.evidenceRow}>
                    <span className={styles.evidenceLabel}>HEARD IN</span>
                    <div className={styles.evidenceChips}>
                      {note.evidence_tracks.map((t) => (
                        <span key={t} className={styles.evidenceChip}>
                          {t}
                        </span>
                      ))}
                    </div>
                  </div>
                ) : null}
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      {actionsList.length > 0 ? (
        <div className={styles.block}>
          <div className={styles.blockHead}>
            <div className={styles.blockLabel}>PRESCRIBED ACTIONS</div>
            <div className={styles.blockSub}>
              Prioritised — click a card for the full why/how
            </div>
          </div>
          <ul className={styles.actionsList}>
            {actionsList.map((action, i) => (
              <RoadmapCard key={`${action.priority}-${i}`} action={action} index={i} />
            ))}
          </ul>
        </div>
      ) : null}
    </section>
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
