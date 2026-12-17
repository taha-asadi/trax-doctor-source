import Link from 'next/link';

import { DoctorCharacter } from '@/components/brand/DoctorCharacter/DoctorCharacter';
import type { AnalysisErrorCode } from '@/lib/api/types';

import styles from './FailedView.module.css';

interface FailedViewProps {
  trackName: string;
  code: AnalysisErrorCode | null;
  detail: string | null;
}

/**
 * Shown when an analysis row has status='failed'. Ported from the
 * retired ProcessingView's failed-card branch — same copy + doctor
 * states (puzzled for parse/format issues, concerned for everything
 * else).
 */
export function FailedView({ trackName, code, detail }: FailedViewProps) {
  const doctorState =
    code === 'parse_failed' || code === 'unsupported_format' ? 'puzzled' : 'concerned';

  const headline = (() => {
    switch (code) {
      case 'parse_failed':
        return "I couldn't read that project.";
      case 'unsupported_format':
        return 'That file type is not on the menu.';
      case 'file_too_large':
        return 'That file is heavier than I can lift.';
      case 'llm_timeout':
        return 'Analysis is taking longer than expected.';
      case 'llm_error':
      case 'analysis_failed':
        return 'I dropped the stethoscope.';
      case 'rate_limited':
        return 'Too many tracks at once.';
      case 'upload_failed':
        return 'I never received the file.';
      default:
        return 'Something went sideways.';
    }
  })();

  const body = (() => {
    switch (code) {
      case 'parse_failed':
        return 'The .als file looks malformed or uses an Ableton version I haven’t learned yet. Try re-saving the project from Ableton, or upload an audio render instead.';
      case 'unsupported_format':
        return 'Only .als, .wav, .mp3, .flac, .aif, and .m4a are accepted.';
      case 'file_too_large':
        return 'The cap is 100 MB while we tune the backend. Try a bounced WAV or a project export without samples.';
      case 'llm_timeout':
        return 'The doctor might just need more time — try again. Complex tracks can take a couple of minutes to walk through the full pipeline. If it keeps timing out, the backend is probably overloaded; give it a minute.';
      case 'llm_error':
      case 'analysis_failed':
        return 'The backend hiccuped mid-analysis. Try uploading again; if it keeps failing we’d love a bug report.';
      case 'rate_limited':
        return 'The backend is rate-limited globally during the beta. Give it a minute and try again.';
      case 'upload_failed':
        return 'The file didn’t reach storage. Check your connection and try again.';
      default:
        return detail || 'An unexpected error happened during analysis.';
    }
  })();

  return (
    <main className={styles.page}>
      <div className={styles.container}>
        <div className={styles.card}>
          <div className={styles.doctorWrap}>
            <DoctorCharacter state={doctorState} size={220} />
          </div>
          <div className={styles.eyebrow}>{trackName}</div>
          <h1 className={styles.title}>{headline}</h1>
          <p className={styles.body}>{body}</p>
          {detail && code !== 'parse_failed' ? (
            <p className={styles.detail}>
              <code>{detail}</code>
            </p>
          ) : null}
          <div className={styles.actions}>
            <Link href="/upload" className={styles.primary}>
              Try another file
            </Link>
          </div>
        </div>
      </div>
    </main>
  );
}
