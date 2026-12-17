'use client';

import Link from 'next/link';
import { useEffect, useState } from 'react';

import { AnalysisHeader } from '@/components/analysis/AnalysisHeader/AnalysisHeader';
import { DashboardHero } from '@/components/analysis/DashboardHero/DashboardHero';
import { DimensionGrid } from '@/components/analysis/DimensionGrid/DimensionGrid';
import { DoctorsPrescription } from '@/components/analysis/DoctorsPrescription/DoctorsPrescription';
import { MasterReportPanel } from '@/components/analysis/MasterReportPanel/MasterReportPanel';
import { MixReportPanel } from '@/components/analysis/MixReportPanel/MixReportPanel';
import { ReferenceComparison } from '@/components/analysis/ReferenceComparison/ReferenceComparison';
import { SectionActiveState } from '@/components/analysis/SectionActiveState/SectionActiveState';
import { StrengthsPanel } from '@/components/analysis/StrengthsPanel/StrengthsPanel';
import { ProcessingWaveform } from '@/components/processing/ProcessingWaveform/ProcessingWaveform';
import type {
  AnalysisErrorCode,
  AnalysisRecord,
  ComparisonData,
  DiagnosisStrength,
  GenreInfo,
  MasterReport,
  MixReport,
  ProjectScores,
  RoadmapAction,
  SseEvent,
  SseStatusStep,
} from '@/lib/api/types';

import styles from './LiveDashboardView.module.css';

interface LiveDashboardViewProps {
  initial: AnalysisRecord;
  streamUrl: string;
}

/**
 * Live, streaming variant of the analysis dashboard.
 *
 * STRICT TOP-DOWN BUILD: each section is in one of three states and the
 * currently-ACTIVE section is always the bottom-most thing on the page.
 *
 *   HIDDEN   — not in the DOM at all (no title, no space)
 *   ACTIVE   — section eyebrow + spinning Quantusphere atom + one-line copy
 *   RENDERED — the section's real component with real data
 *
 * Section order is "fast data first, slow data last" so the page feels
 * responsive even before the long AI pass finishes:
 *
 *   ALS:   hero → dimensions → comparison → strengths → prescription
 *   audio: comparison → strengths → mix → master → prescription
 *
 * Sections that don't apply to the upload type never mount (.als skips
 * mix/master entirely; audio skips hero/dimensions).
 *
 * Event → state mapping:
 *   status (step) → currentStep (drives ACTIVE-state copy)
 *   stats         → scores + bpm/key/genre + overallScore (hero + dims)
 *   audio_ready   → bpm/key/genre + duration (header for audio)
 *   comparison    → comparison (drives reference + strengths)
 *   diagnosis_chunk → liveDiagnosis (streams into Prescription ACTIVE)
 *   mix_report    → mixReport
 *   master_report → masterReport
 *   action_plan   → roadmap + diagnosisStrengths (drives prescription)
 *   done          → terminal='done'
 *   error         → terminal='error'
 */
export function LiveDashboardView({ initial, streamUrl }: LiveDashboardViewProps) {
  const [scores, setScores] = useState<ProjectScores | null>(initial.scores);
  const [bpm, setBpm] = useState<number | null>(initial.bpm);
  const [musicalKey, setMusicalKey] = useState<string | null>(initial.key);
  const [detectedGenre, setDetectedGenre] = useState<string | null>(initial.detected_genre);
  const [duration, setDuration] = useState<number | null>(initial.duration_seconds);
  const [overallScore, setOverallScore] = useState<number | null>(initial.overall_score);
  const [genreFitPct, setGenreFitPct] = useState<number | null>(null);
  const [comparison, setComparison] = useState<ComparisonData | null>(
    initial.comparison as ComparisonData | null,
  );
  const [roadmap, setRoadmap] = useState<RoadmapAction[] | null>(
    initial.roadmap as RoadmapAction[] | null,
  );
  const [mixReport, setMixReport] = useState<MixReport | null>(
    initial.mix_report as MixReport | null,
  );
  const [masterReport, setMasterReport] = useState<MasterReport | null>(
    initial.master_report as MasterReport | null,
  );
  const [diagnosisStrengths, setDiagnosisStrengths] = useState<
    DiagnosisStrength[] | null
  >(null);
  const [liveDiagnosis, setLiveDiagnosis] = useState('');
  const [currentStep, setCurrentStep] = useState<SseStatusStep | null>(null);
  const [terminal, setTerminal] = useState<'done' | 'error' | null>(null);

  // Lock the two comparison-derived strength lists at first non-empty
  // arrival so re-renders or unexpected re-emits can't visibly mutate
  // them after they've landed.
  const [lockedStandout, setLockedStandout] = useState<string[] | null>(null);
  const [lockedSignatures, setLockedSignatures] = useState<string[] | null>(null);

  const trackName = initial.track_name ?? initial.file_name;
  const fileType = initial.file_type;
  const analysisSource = initial.analysis_source ?? (fileType === 'als' ? 'als' : 'audio');
  const isAudio = analysisSource === 'audio';

  // Browser tab title — "Analyzing X" while streaming, "X · 66/100"
  // once done, "X · Analysis failed" on error.
  useEffect(() => {
    if (terminal === 'done') {
      const score = overallScore ?? scores?.total ?? null;
      document.title = score != null
        ? `${trackName} · ${Math.round(score)}/100 · TRAX Doctor`
        : `${trackName} · TRAX Doctor`;
    } else if (terminal === 'error') {
      document.title = `${trackName} · Analysis failed · TRAX Doctor`;
    } else {
      document.title = `Analyzing ${trackName} · TRAX Doctor`;
    }
  }, [terminal, trackName, overallScore, scores]);

  // Open the SSE stream once per mount. Strict-mode-safe via deferred
  // setTimeout(0) + per-effect cancellation flag — see /processing
  // retirement notes for the bug we sidestep.
  useEffect(() => {
    if (terminal !== null) return;

    let cancelled = false;
    const abort = new AbortController();

    const tid = window.setTimeout(() => {
      if (cancelled) return;

      void (async () => {
        try {
          const res = await fetch(streamUrl, {
            method: 'POST',
            signal: abort.signal,
            credentials: 'same-origin',
          });
          if (cancelled) return;
          console.log(`[live-dashboard] stream POST → ${res.status}`);
          if (!res.ok || !res.body) {
            const detail = await res.text().catch(() => '');
            setTerminal('error');
            console.error(
              `[live-dashboard] stream failed (${res.status}): ${detail}`,
            );
            return;
          }
          await consumeSse(res.body, (event) => dispatchEvent(event));
        } catch (e) {
          if (cancelled || abort.signal.aborted) return;
          const message = e instanceof Error ? e.message : String(e);
          console.error('[live-dashboard] stream error', message);
          setTerminal('error');
        }
      })();
    }, 0);

    return () => {
      cancelled = true;
      window.clearTimeout(tid);
      abort.abort();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const dispatchEvent = (event: SseEvent) => {
    if (event.type === 'diagnosis_chunk') {
      console.log(`[sse.client] diagnosis_chunk (len=${event.payload.chunk.length})`);
    } else {
      console.log(`[sse.client] ${event.type}`, event.payload);
    }
    switch (event.type) {
      case 'status':
        setCurrentStep(event.payload.step);
        return;
      case 'stats': {
        const s = event.payload;
        if (typeof s.stats.bpm === 'number') setBpm(s.stats.bpm);
        if (s.stats.key) setMusicalKey(s.stats.key);
        const genre = (s.genre as GenreInfo | undefined)?.detected;
        if (genre) setDetectedGenre(genre);
        if (s.scores) {
          setScores(s.scores);
          setOverallScore(Math.round(s.scores.total));
        }
        return;
      }
      case 'audio_ready': {
        const a = event.payload;
        if (typeof a.stats.bpm === 'number') setBpm(a.stats.bpm);
        if (a.stats.key) setMusicalKey(a.stats.key);
        const genre = (a.genre as GenreInfo | undefined)?.detected;
        if (genre) setDetectedGenre(genre);
        const dur = (a.audio_metadata as { duration_seconds?: number } | undefined)
          ?.duration_seconds;
        if (typeof dur === 'number') setDuration(Math.round(dur));
        return;
      }
      case 'diagnosis_chunk':
        setLiveDiagnosis((prev) => prev + event.payload.chunk);
        return;
      case 'comparison': {
        const c = event.payload as ComparisonData;
        setComparison(c);
        if (typeof c.overall_genre_fit === 'number') {
          setGenreFitPct(c.overall_genre_fit);
        } else if (typeof c.genre_fit_pct === 'number') {
          setGenreFitPct(c.genre_fit_pct);
        }
        setLockedStandout((prev) => {
          if (prev !== null) return prev;
          const list = c.standout_strengths ?? [];
          return list.length > 0 ? list : null;
        });
        setLockedSignatures((prev) => {
          if (prev !== null) return prev;
          const list = c.style_signatures ?? [];
          return list.length > 0 ? list : null;
        });
        return;
      }
      case 'mix_report':
        setMixReport(event.payload as MixReport);
        return;
      case 'master_report':
        setMasterReport(event.payload as MasterReport);
        return;
      case 'action_plan': {
        const a = event.payload;
        console.log(
          `[live-dashboard] action_plan items=${a.action_plan?.length ?? 0}, strengths=${a.strengths?.length ?? 0}`,
        );
        setRoadmap(a.action_plan);
        setDiagnosisStrengths((prev) => {
          if (prev && prev.length > 0) return prev;
          return a.strengths && a.strengths.length > 0 ? a.strengths : prev;
        });
        return;
      }
      case 'done':
        setTerminal('done');
        return;
      case 'error':
        console.error('[live-dashboard] error event', event.payload.detail);
        setTerminal('error');
        return;
      default:
        return;
    }
  };

  // ── Section state machine ───────────────────────────────────────────
  //
  // Strict top-down: walk sections in visual order; first non-populated
  // section is ACTIVE, everything after is HIDDEN, everything before is
  // RENDERED. When `terminal` is set, any still-non-populated sections
  // stay HIDDEN (don't promote to ACTIVE — the stream is over).
  type SectionId =
    | 'hero'
    | 'dimensions'
    | 'comparison'
    | 'mix'
    | 'master'
    | 'strengths'
    | 'prescription';
  type SectionState = 'hidden' | 'active' | 'rendered';

  // Fast-first ordering: fast deterministic data shows up while the AI
  // pass runs in the background. The Prescription section (Notes +
  // Actions, ~90-120s) lands last as the dashboard's climax.
  const sectionsForSource: Record<'als' | 'audio', SectionId[]> = {
    als: ['hero', 'dimensions', 'comparison', 'strengths', 'prescription'],
    audio: ['comparison', 'strengths', 'mix', 'master', 'prescription'],
  };
  const order = sectionsForSource[isAudio ? 'audio' : 'als'];

  // Strengths only depends on the comparison engine output (no LLM
  // strengths anymore — those moved into Prescription's notes block).
  const strengthsHasData =
    (lockedStandout !== null && lockedStandout.length > 0) ||
    (lockedSignatures !== null && lockedSignatures.length > 0);

  // Prescription is populated when either the roadmap OR the LLM notes
  // have arrived. Both come from the same action_plan SSE event so in
  // practice they land together, but treating them as separate
  // populators keeps the gate tolerant of one-or-the-other emission.
  const prescriptionHasData =
    (roadmap !== null && roadmap.length > 0) ||
    (diagnosisStrengths !== null && diagnosisStrengths.length > 0);

  const populated: Record<SectionId, boolean> = {
    hero: scores !== null,
    dimensions: scores !== null,
    comparison: comparison !== null,
    mix: mixReport !== null,
    master: masterReport !== null,
    strengths: strengthsHasData,
    prescription: prescriptionHasData,
  };

  const sectionStates = new Map<SectionId, SectionState>();
  let foundActive = false;
  for (const id of order) {
    if (populated[id]) {
      sectionStates.set(id, 'rendered');
    } else if (!foundActive && terminal === null) {
      sectionStates.set(id, 'active');
      foundActive = true;
    } else {
      sectionStates.set(id, 'hidden');
    }
  }

  // Header is always rendered. Whether to show its stats row depends on
  // whether ANY stat has arrived — hide the whole dl until we have
  // something to put in it.
  const headerHasStats =
    bpm !== null || musicalKey !== null || duration !== null || detectedGenre !== null;
  const headerPending = terminal === null;

  // Stable comparison object for StrengthsPanel — locked lists never
  // mutate after first non-empty arrival.
  const stableComparisonForStrengths: ComparisonData | null = comparison
    ? {
        ...comparison,
        standout_strengths: lockedStandout ?? comparison.standout_strengths ?? [],
        style_signatures: lockedSignatures ?? comparison.style_signatures ?? [],
      }
    : null;

  const renderSection = (id: SectionId) => {
    const state = sectionStates.get(id) ?? 'hidden';
    if (state === 'hidden') return null;

    if (state === 'active') {
      // Prescription is the section that hosts the live diagnosis
      // prose — it's the one ACTIVE during the long AI-step window
      // where Claude is dictating. Other active sections show just
      // the atom + copy.
      const showProse = id === 'prescription' && currentStep === 'ai';
      return (
        <SectionActiveState
          key={`active-${id}`}
          label={sectionLabel(id)}
          copy={activeCopy(id, currentStep, detectedGenre)}
          prose={showProse ? liveDiagnosis : undefined}
        />
      );
    }

    // RENDERED — mount the real component with real data.
    switch (id) {
      case 'hero':
        return (
          <DashboardHero
            key="hero"
            scores={scores}
            detectedGenre={detectedGenre}
            genreFitPct={genreFitPct}
            analysisSource={analysisSource}
          />
        );
      case 'dimensions':
        return <DimensionGrid key="dimensions" scores={scores} />;
      case 'comparison':
        return <ReferenceComparison key="comparison" comparison={comparison} />;
      case 'mix':
        return <MixReportPanel key="mix" report={mixReport} />;
      case 'master':
        return <MasterReportPanel key="master" report={masterReport} />;
      case 'strengths':
        return (
          <StrengthsPanel
            key="strengths"
            comparison={stableComparisonForStrengths}
          />
        );
      case 'prescription':
        return (
          <DoctorsPrescription
            key="prescription"
            notes={diagnosisStrengths}
            actions={roadmap}
          />
        );
      default:
        return null;
    }
  };

  return (
    <>
      {/* Decorative waveform behind the hero — fades out once the
          analysis is done so the static dashboard reads as settled. */}
      <div
        className={`${styles.waveformWrap} ${terminal === 'done' ? styles.waveformFaded : ''}`}
        aria-hidden="true"
      >
        <ProcessingWaveform bars={120} seed={31} />
      </div>

      <AnalysisHeader
        trackName={trackName}
        fileType={fileType}
        bpm={bpm}
        musicalKey={musicalKey}
        durationSeconds={duration}
        detectedGenre={detectedGenre}
        overallScore={overallScore}
        analysisSource={analysisSource}
        pending={headerPending}
        showStats={headerHasStats}
      />

      {isAudio ? (
        <div className={styles.audioBanner}>
          <div className={styles.audioBannerLeft}>
            <strong>Audio-based analysis.</strong>
            <span>
              {' '}
              Upload an Ableton <code>.als</code> project for track-level detail —
              per-track scoring, harmonic journey, and full MIDI prescriptions.
            </span>
          </div>
          <Link href="/upload" className={styles.audioBannerLink}>
            Upload .als
          </Link>
        </div>
      ) : null}

      {/* Section stack — hidden sections don't mount, active sections
          render SectionActiveState, rendered sections render the real
          component. The page literally ends at the bottom of the
          currently-active (or last-rendered) section. */}
      {order.map(renderSection)}

      {terminal === 'error' ? (
        <div className={styles.errorBanner}>
          <strong>Stream ended with an error.</strong>{' '}
          Try refreshing — or upload again if the issue persists.
        </div>
      ) : null}
    </>
  );
}

// ── Active-state copy ─────────────────────────────────────────────────

type SectionId =
  | 'hero'
  | 'dimensions'
  | 'comparison'
  | 'mix'
  | 'master'
  | 'strengths'
  | 'prescription';

function sectionLabel(id: SectionId): string {
  switch (id) {
    case 'hero':
      return 'OVERALL ASSESSMENT';
    case 'dimensions':
      return 'DIMENSIONS';
    case 'comparison':
      return 'REFERENCE COMPARISON';
    case 'mix':
      return 'MIX REPORT';
    case 'master':
      return 'MASTER REPORT';
    case 'strengths':
      return 'STRENGTHS';
    case 'prescription':
      return "DOCTOR'S PRESCRIPTION";
  }
}

function formatGenreInline(g: string | null): string {
  if (!g) return 'the genre';
  return g.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase());
}

/**
 * Per-section ACTIVE copy. Step-aware where useful — e.g. the Roadmap
 * section's copy changes through the AI step ("Doctor is dictating…")
 * vs the roadmap step ("Drawing up your prescription…"). Other sections
 * use a single sensible default since they don't span multiple steps.
 */
function activeCopy(
  id: SectionId,
  step: SseStatusStep | null,
  genre: string | null,
): string {
  switch (id) {
    case 'hero':
      return 'Computing your overall score…';
    case 'dimensions':
      return 'Tabulating each dimension…';
    case 'comparison':
      return `Comparing your session to ${formatGenreInline(genre)} norms…`;
    case 'mix':
      return 'Reading the mix (frequency, dynamics, stereo)…';
    case 'master':
      return 'Reading the master (LUFS, headroom)…';
    case 'strengths':
      return 'Reading standout moments from the comparison…';
    case 'prescription':
      // Prescription spans the longest window — ai step, roadmap step.
      // Tailor copy to whichever step is firing right now.
      if (step === 'ai') {
        return 'Doctor is dictating the diagnosis…';
      }
      if (step === 'roadmap') {
        return 'Drawing up your prescription…';
      }
      return 'Doctor is consulting…';
  }
}

// ── SSE plumbing ──────────────────────────────────────────────────────

async function consumeSse(
  body: ReadableStream<Uint8Array>,
  onEvent: (e: SseEvent) => void,
): Promise<void> {
  const STALL_MS = 5 * 60 * 1000;
  const reader = body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  let stallTimer: number | null = null;

  const armStallTimer = () => {
    if (stallTimer !== null) window.clearTimeout(stallTimer);
    stallTimer = window.setTimeout(() => {
      console.warn(`[live-dashboard] no chunks for ${STALL_MS}ms — treating as stalled`);
      void reader.cancel().catch(() => {});
    }, STALL_MS);
  };

  armStallTimer();

  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      armStallTimer();
      buffer += decoder.decode(value, { stream: true });
      let split: number;
      while ((split = buffer.indexOf('\n\n')) >= 0) {
        const frame = buffer.slice(0, split);
        buffer = buffer.slice(split + 2);
        const event = parseSseFrame(frame);
        if (event) onEvent(event);
      }
    }
  } finally {
    if (stallTimer !== null) window.clearTimeout(stallTimer);
  }
}

function parseSseFrame(block: string): SseEvent | null {
  let eventType = 'message';
  let dataLine: string | null = null;
  for (const line of block.split('\n')) {
    if (line.startsWith('event: ')) {
      eventType = line.slice(7).trim();
    } else if (line.startsWith('data: ')) {
      dataLine = (dataLine ?? '') + line.slice(6);
    }
  }
  if (dataLine === null) return null;
  let payload: unknown;
  try {
    payload = JSON.parse(dataLine);
  } catch {
    payload = dataLine;
  }
  return { type: eventType, payload } as SseEvent;
}

/** Suppress unused error code import — kept available for the future
 *  FailedView refactor that pulls error-code-specific copy. */
export type _LiveErrorCode = AnalysisErrorCode;
