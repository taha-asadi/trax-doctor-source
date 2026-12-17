'use client';

import Link from 'next/link';
import { useEffect, useRef, useState } from 'react';

import { AnalysisHeader } from '@/components/analysis/AnalysisHeader/AnalysisHeader';
import { BuddyActions } from '@/components/buddy/BuddyActions/BuddyActions';
import {
  ChatInterface,
  type ChatInterfaceHandle,
  type ChatMessage,
} from '@/components/buddy/ChatInterface/ChatInterface';
import { StudioWaitlistModal } from '@/components/buddy/StudioWaitlistModal/StudioWaitlistModal';
import { TellMeMoreExpansion } from '@/components/buddy/TellMeMoreExpansion/TellMeMoreExpansion';
import { TheBigThing } from '@/components/buddy/TheBigThing/TheBigThing';
import type {
  AnalysisRecord,
  GenreInfo,
  SseEvent,
  SseStatusStep,
} from '@/lib/api/types';

import styles from './LiveBuddyView.module.css';

// ── Progressive narrative — step-aware active copy ──────────────────
//
// Defined ABOVE LiveBuddyView even though function declarations are
// JS-hoisted: Next.js dev mode (Turbopack + 'use client') has been
// observed to break the ordering during HMR, surfacing as
// "ReferenceError: buddyActiveCopy is not defined" at runtime even
// when the source compiles clean. Keeping helpers above the consumer
// sidesteps it.

function formatGenreInline(g: string | null): string {
  if (!g) return 'the genre';
  return g.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase());
}

interface BuddyActiveCopyArgs {
  step: SseStatusStep | null;
  verdictLoading: boolean;
  terminal: 'done' | 'error' | null;
  detectedGenre: string | null;
  trackCount: number | null;
}

/**
 * The wait between upload and verdict is the longest stretch on the
 * page. Step-aware copy keeps producers oriented: "Reading your
 * project structure…" → "Counting your tracks (78 tracks detected)…"
 * → "Comparing to Progressive Trance norms…" → "Writing your verdict…"
 * → settled.
 *
 * Falls back to the legacy "Doctor is forming the verdict…" when we
 * have no step info yet (haven't received the first status event).
 */
function buddyActiveCopy({
  step,
  verdictLoading,
  terminal,
  detectedGenre,
  trackCount,
}: BuddyActiveCopyArgs): string {
  // After the SSE stream's `done` event lands and we're hitting the
  // verdict endpoint, the step from the stream is past and we're
  // explicitly in "writing the verdict" land.
  if (verdictLoading && terminal === 'done') {
    return 'Writing your verdict…';
  }
  switch (step) {
    case 'parse':
      return 'Reading your project structure…';
    case 'score':
      return trackCount
        ? `Counting your tracks (${trackCount} tracks detected)…`
        : 'Counting your tracks…';
    case 'comparison':
      return `Comparing to ${formatGenreInline(detectedGenre)} norms…`;
    case 'ai':
      return 'Writing your verdict…';
    case 'roadmap':
      return 'Drawing up your prescription…';
    case 'mix':
      return 'Reading the mix…';
    case 'master':
      return 'Reading the master…';
    default:
      return 'Doctor is forming the verdict…';
  }
}

interface LiveBuddyViewProps {
  /** Server-fetched row snapshot. Includes verdict + tell_me_more +
   *  chat_history when the row is complete and they've been generated
   *  previously. */
  initial: AnalysisRecord & {
    verdict?: string | null;
    tell_me_more?: {
      big_thing: string;
      quick_win: string;
      honest_take: string;
    } | null;
    chat_history?: ChatMessage[];
  };
  /** SSE endpoint for processing rows. null for already-complete rows
   *  (no stream needed). */
  streamUrl: string | null;
  /** Verdict / expand / chat endpoints. Parameterised so we can point
   *  the smoke harness elsewhere if needed. */
  verdictUrl: string;
  expandUrl: string;
  chatUrl: string;
}

interface Expansion {
  big_thing: string;
  quick_win: string;
  honest_take: string;
}

/**
 * Live, streaming Buddy view at /analyses/[id].
 *
 * Two upstream sources of data:
 *   1. The SSE analysis stream (only when status='processing'). We
 *      consume `stats` / `audio_ready` to keep the header chips fresh,
 *      `status` to drive the active-state copy, and `done` to know it's
 *      time to fetch the verdict. We ignore comparison / mix / master /
 *      action_plan events here — those are the Technical Audit's
 *      concern. The verdict endpoint reads the persisted row directly
 *      so we don't have to re-thread that data through state.
 *   2. The verdict / expand / chat endpoints. Verdict is auto-fetched
 *      on mount for complete rows that don't yet have one cached.
 *      Expand is fetched lazily on Tell Me More click. Chat streams on
 *      each user message.
 *
 * State transitions:
 *   - status='processing': open SSE, show TheBigThing in ACTIVE state
 *     with "Doctor is forming the verdict…", buttons disabled, chat
 *     disabled. When SSE done fires, POST to verdict endpoint.
 *   - status='complete' + verdict cached: show TheBigThing rendered,
 *     buttons enabled, chat ready.
 *   - status='complete' + no verdict: auto-fetch verdict on mount.
 */
export function LiveBuddyView({
  initial,
  streamUrl,
  verdictUrl,
  expandUrl,
  chatUrl,
}: LiveBuddyViewProps) {
  // Header chips state (mirror LiveDashboardView's pattern).
  const [bpm, setBpm] = useState<number | null>(initial.bpm);
  const [musicalKey, setMusicalKey] = useState<string | null>(initial.key);
  const [detectedGenre, setDetectedGenre] = useState<string | null>(initial.detected_genre);
  const [duration, setDuration] = useState<number | null>(initial.duration_seconds);
  const [overallScore, setOverallScore] = useState<number | null>(initial.overall_score);
  const [currentStep, setCurrentStep] = useState<SseStatusStep | null>(null);
  // Number of tracks detected (from the stats event's tracks payload).
  // Drives the "Counting your tracks (N tracks detected)…" progressive
  // copy during the score step. Only populated during streaming —
  // complete rows render the verdict directly so this stays null and
  // unused.
  const [trackCount, setTrackCount] = useState<number | null>(null);

  // Buddy state.
  const [verdict, setVerdict] = useState<string | null>(initial.verdict ?? null);
  const [verdictPulse, setVerdictPulse] = useState(false);
  const [verdictLoading, setVerdictLoading] = useState(false);
  // Auto-expand Tell Me More if the row already has a cached expansion
  // (returning visit or carry-over from a previous session). Producers
  // see the full verdict story immediately without an extra click,
  // and the BuddyActions button shows "Collapse" so they know they
  // can hide it again.
  const initialExpansion = (initial.tell_me_more ?? null) as Expansion | null;
  const hasCachedExpansion = !!(
    initialExpansion &&
    initialExpansion.big_thing &&
    initialExpansion.quick_win &&
    initialExpansion.honest_take
  );
  const [expansionOpen, setExpansionOpen] = useState(hasCachedExpansion);
  const [expansion, setExpansion] = useState<Expansion | null>(initialExpansion);
  const [expansionLoading, setExpansionLoading] = useState(false);
  const [expansionError, setExpansionError] = useState<string | null>(null);
  const [chatHistory, setChatHistory] = useState<ChatMessage[]>(initial.chat_history ?? []);
  const [waitlistOpen, setWaitlistOpen] = useState(false);
  // Chat layout toggle — balanced (60/40) vs expanded (30/70). Read
  // from localStorage on mount so the producer's preference survives
  // reloads. Desktop-only feature; CSS hides the toggle button below
  // 1024px and the layout drops to single column there anyway.
  const [chatExpanded, setChatExpanded] = useState(false);
  useEffect(() => {
    try {
      const stored = window.localStorage.getItem('trax.buddy.chatExpanded');
      if (stored === '1') setChatExpanded(true);
    } catch {
      /* localStorage unavailable (private mode etc) — silently fall back */
    }
  }, []);
  const onToggleChatExpanded = () => {
    setChatExpanded((prev) => {
      const next = !prev;
      try {
        window.localStorage.setItem('trax.buddy.chatExpanded', next ? '1' : '0');
      } catch {
        /* ignore */
      }
      return next;
    });
  };

  // Clear-chat handler — invoked by ChatInterface after the producer
  // confirms in its modal. Hits the DELETE endpoint to wipe the row's
  // persisted chat_history, then resets local state.
  const onClearChat = async () => {
    const res = await fetch(chatUrl, {
      method: 'DELETE',
      credentials: 'same-origin',
    });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      throw new Error(
        (body as { detail?: string; error?: string }).detail ??
          (body as { error?: string }).error ??
          `Clear failed (${res.status})`,
      );
    }
    setChatHistory([]);
  };
  const [terminal, setTerminal] = useState<'done' | 'error' | null>(
    initial.status === 'complete' ? 'done' : null,
  );

  // ── React-safe fetch guards ────────────────────────────────────────
  //
  // Previous bug: putting `verdictLoading` in the verdict-effect deps
  // caused the cleanup to fire when we set it to true, which set
  // `cancelled = true`, which caused the in-flight fetch's success
  // handler to bail. The DB got the verdict (proxy persistence ran
  // server-side) but the client never applied it — UI stuck on
  // "Doctor is writing the verdict…" forever.
  //
  // Fix: use refs for "we've already started this fetch" rather than
  // state, so the deps stay narrow (only the trigger conditions, not
  // the side-effect state). Refs also survive strict-mode synthetic
  // unmount-remount without re-firing.
  const verdictFetchStartedRef = useRef(false);
  const expansionFetchStartedRef = useRef(false);

  const chatRef = useRef<ChatInterfaceHandle | null>(null);

  const trackName = initial.track_name ?? initial.file_name;
  const fileType = initial.file_type;
  const analysisSource = initial.analysis_source ?? (fileType === 'als' ? 'als' : 'audio');
  const isPending = terminal === null;
  const headerHasStats =
    bpm !== null || musicalKey !== null || duration !== null || detectedGenre !== null;

  // Browser tab title — Buddy variant.
  useEffect(() => {
    if (terminal === 'done') {
      document.title = `${trackName} · TRAX`;
    } else if (terminal === 'error') {
      document.title = `${trackName} · Analysis failed · TRAX`;
    } else {
      document.title = `Analyzing ${trackName} · TRAX`;
    }
  }, [terminal, trackName]);

  // ── SSE stream consumer (processing rows only) ───────────────────
  useEffect(() => {
    if (!streamUrl) return;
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
          if (!res.ok || !res.body) {
            setTerminal('error');
            return;
          }
          await consumeSse(res.body, (e) => dispatchEvent(e));
        } catch (e) {
          if (cancelled || abort.signal.aborted) return;
          console.error('[buddy] stream error', e);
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
        if (s.scores) setOverallScore(Math.round(s.scores.total));
        // Capture track count for the progressive narrative copy
        // ("Counting your tracks (78 tracks detected)…").
        if (Array.isArray(s.tracks)) setTrackCount(s.tracks.length);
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
      case 'done':
        setTerminal('done');
        return;
      case 'error':
        console.error('[buddy] error event', event.payload.detail);
        setTerminal('error');
        return;
      default:
        return;
    }
  };

  // ── Verdict fetch ────────────────────────────────────────────────
  //
  // Trigger: terminal flipped to 'done' AND we don't already have a
  // verdict. Marks the row's verdict column on completion (server-
  // side), so subsequent visits return the cached value immediately.
  //
  // Strict-mode safe pattern: defer the actual fetch via setTimeout(0)
  // so the mount/unmount/mount cycle resolves before we claim the
  // ref. Cleanup cancels the timer + the in-flight cancelled flag,
  // but only if the fetch hasn't already committed its result.
  useEffect(() => {
    if (terminal !== 'done') return;
    if (verdict && verdict.trim().length > 0) return;
    if (verdictFetchStartedRef.current) return;

    let cancelled = false;
    const tid = window.setTimeout(() => {
      if (cancelled) return;
      if (verdictFetchStartedRef.current) return;
      verdictFetchStartedRef.current = true;
      setVerdictLoading(true);

      void (async () => {
        try {
          const res = await fetch(verdictUrl, {
            method: 'POST',
            credentials: 'same-origin',
          });
          if (cancelled) return;
          if (!res.ok) {
            const body = await res.json().catch(() => ({}));
            console.error('[buddy] verdict fetch failed', body);
            return;
          }
          const body = (await res.json()) as { verdict?: string };
          if (cancelled) return;
          if (body.verdict) {
            setVerdict(body.verdict);
            setVerdictPulse(true);
            window.setTimeout(() => setVerdictPulse(false), 1800);
          }
        } catch (e) {
          if (cancelled) return;
          console.error('[buddy] verdict fetch error', e);
        } finally {
          if (!cancelled) setVerdictLoading(false);
        }
      })();
    }, 0);

    return () => {
      cancelled = true;
      window.clearTimeout(tid);
    };
    // verdictLoading deliberately NOT in deps — it's a side-effect we
    // own, not a trigger. Putting it here caused the cleanup-on-state-
    // change cycle that wedged this effect's cancelled flag.
  }, [terminal, verdict, verdictUrl]);

  // ── Tell Me More ─────────────────────────────────────────────────
  //
  // Same ref-guard pattern as the verdict fetch: an event handler
  // (not a useEffect), but we still guard against double-click /
  // stale-render duplicate calls with a ref so we don't pay for
  // the LLM twice.
  const onTellMeMore = async () => {
    if (!verdict) return;
    setExpansionOpen(true);
    if (expansion) return; // Already cached locally.
    if (expansionFetchStartedRef.current) return;
    expansionFetchStartedRef.current = true;
    setExpansionLoading(true);
    setExpansionError(null);
    try {
      const res = await fetch(expandUrl, {
        method: 'POST',
        credentials: 'same-origin',
      });
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new Error(
          (body as { detail?: string; error?: string }).detail ??
            (body as { error?: string }).error ??
            `Request failed (${res.status})`,
        );
      }
      const body = (await res.json()) as Expansion;
      setExpansion({
        big_thing: body.big_thing,
        quick_win: body.quick_win,
        honest_take: body.honest_take,
      });
    } catch (e) {
      setExpansionError(e instanceof Error ? e.message : String(e));
      expansionFetchStartedRef.current = false; // Allow retry on error
    } finally {
      setExpansionLoading(false);
    }
  };

  const onCollapseTellMeMore = () => {
    setExpansionOpen(false);
  };

  const onAskAnything = () => {
    chatRef.current?.focusInput();
  };

  const onAdaptToTemplate = () => {
    setWaitlistOpen(true);
  };

  // ── Chat ─────────────────────────────────────────────────────────
  //
  // The ChatInterface yields a ReadableStream of text deltas. We
  // tee that into a buffer locally so we can commit the full
  // turn pair (user + assistant) to `chatHistory` on stream
  // completion. The server-side route also writes to the row's
  // chat_history so future loads have the conversation.
  const onSend = async (message: string): Promise<ReadableStream<string> | null> => {
    const res = await fetch(chatUrl, {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message, history: chatHistory }),
    });
    if (!res.ok || !res.body) {
      throw new Error(`Chat request failed (${res.status})`);
    }

    let assistantText = '';
    const userMsg: ChatMessage = {
      role: 'user',
      content: message,
      created_at: new Date().toISOString(),
    };

    const transform = new TransformStream<Uint8Array, string>({
      transform(chunk, controller) {
        const text = new TextDecoder().decode(chunk, { stream: true });
        // The stream is SSE-framed. We parse out the `chunk` events
        // here so the chat UI gets plain text deltas.
        const events = parseSseChunks(text);
        for (const ev of events) {
          if (ev.event === 'chunk') {
            try {
              const obj = JSON.parse(ev.data) as { text?: string };
              if (typeof obj.text === 'string' && obj.text.length > 0) {
                assistantText += obj.text;
                controller.enqueue(obj.text);
              }
            } catch {
              /* ignore malformed */
            }
          } else if (ev.event === 'done') {
            const assistantMsg: ChatMessage = {
              role: 'assistant',
              content: assistantText,
              created_at: new Date().toISOString(),
            };
            setChatHistory((prev) => [...prev, userMsg, assistantMsg]);
          } else if (ev.event === 'error') {
            try {
              const obj = JSON.parse(ev.data) as { detail?: string };
              controller.error(new Error(obj.detail ?? 'Chat error'));
            } catch {
              controller.error(new Error('Chat error'));
            }
          }
        }
      },
    });

    return res.body.pipeThrough(transform);
  };

  // ── Progressive narrative ────────────────────────────────────────
  //
  // The wait between upload and verdict is 60-120s. Filling that wait
  // with step-aware copy tied to the SSE status events makes the page
  // feel productive instead of stuck. Same pattern as the audit's
  // SectionActiveState — but here it lives on THE BIG THING since
  // that's the only thing on screen.
  const verdictActiveCopy = buddyActiveCopy({
    step: currentStep,
    verdictLoading,
    terminal,
    detectedGenre,
    trackCount,
  });

  // ── Early chat access ────────────────────────────────────────────
  //
  // Chat enables AS SOON AS any structural data lands (header chips
  // populated), not when the verdict lands. The LLM can answer basic
  // session questions ("how many tracks do I have?", "what's my BPM?")
  // using the partial data the backend has already persisted to the
  // row. Producers engaging with chat during the wait IS the product
  // experience we want.
  const chatEnabled = headerHasStats || !!verdict;
  const chatPlaceholder = !chatEnabled
    ? 'Verdict loading…'
    : 'Ask anything about your track…';

  // Phase 5.5 — completed turn pairs = chatHistory.length / 2. The
  // backend persists chat_messages_count separately (canonical source);
  // we derive locally here so the banner can render without a usage
  // round-trip. Both numbers stay in sync because the chat proxy
  // increments chat_messages_count by 1 per completed turn pair.
  // Phase 5.6.0 — chat-limit derivation removed. TRAX is single-tier
  // free; no cap and no banner.

  return (
    <>
      <AnalysisHeader
        trackName={trackName}
        fileType={fileType}
        bpm={bpm}
        musicalKey={musicalKey}
        durationSeconds={duration}
        detectedGenre={detectedGenre}
        overallScore={overallScore}
        analysisSource={analysisSource}
        pending={isPending}
        showStats={headerHasStats}
      />

      {/* Two-column layout on desktop (≥1024px), stacked on tablet+
          mobile. LEFT holds the verdict block + action row + audit
          link; RIGHT holds the chat (sticky to viewport so it stays
          visible while the producer reads / interacts with the left
          column). When the producer toggles "expand chat" on
          desktop, the grid switches to ~30/70 so chat takes priority. */}
      <div
        className={`${styles.layoutGrid} ${chatExpanded ? styles.expanded : ''}`}
      >
        <div className={styles.leftCol}>
          <TheBigThing
            verdict={verdict}
            activeCopy={verdictActiveCopy}
            pulseOnAppear={verdictPulse}
            connected={expansionOpen}
          />

          {expansionOpen ? (
            <TellMeMoreExpansion
              loading={expansionLoading}
              expansion={expansion}
              error={expansionError}
            />
          ) : null}

          {/* Phase 5.6.0 — single action row for everyone. Tell Me
              More is no longer gated. */}
          <BuddyActions
            disabled={!verdict}
            expansionOpen={expansionOpen}
            onTellMeMore={onTellMeMore}
            onCollapseTellMeMore={onCollapseTellMeMore}
            onAskAnything={onAskAnything}
            onAdaptToTemplate={onAdaptToTemplate}
          />

          <div className={styles.auditLinkWrap}>
            <Link href={`/analyses/${initial.id}/audit`} className={styles.auditLink}>
              See the technical audit
              <span aria-hidden="true">→</span>
            </Link>
          </div>

          {terminal === 'error' ? (
            <div className={styles.errorBanner}>
              <strong>Stream ended with an error.</strong>{' '}
              Try refreshing — or upload again if the issue persists.
            </div>
          ) : null}
        </div>

        <div className={styles.rightCol}>
          <ChatInterface
            ref={chatRef}
            history={chatHistory}
            disabled={!chatEnabled}
            onSend={onSend}
            placeholder={chatPlaceholder}
            expanded={chatExpanded}
            onToggleExpand={onToggleChatExpanded}
            onClearChat={onClearChat}
          />
        </div>
      </div>

      <StudioWaitlistModal
        open={waitlistOpen}
        onClose={() => setWaitlistOpen(false)}
        analysisId={initial.id}
        source="studio_modal_buddy"
      />
    </>
  );
}

// ── SSE plumbing (mirrors LiveDashboardView's helpers) ───────────────

async function consumeSse(
  body: ReadableStream<Uint8Array>,
  onEvent: (e: SseEvent) => void,
): Promise<void> {
  const STALL_MS = 5 * 60 * 1000;
  const reader = body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  let stallTimer: number | null = null;

  const arm = () => {
    if (stallTimer !== null) window.clearTimeout(stallTimer);
    stallTimer = window.setTimeout(() => {
      void reader.cancel().catch(() => {});
    }, STALL_MS);
  };
  arm();

  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      arm();
      buffer += decoder.decode(value, { stream: true });
      let split: number;
      while ((split = buffer.indexOf('\n\n')) >= 0) {
        const frame = buffer.slice(0, split);
        buffer = buffer.slice(split + 2);
        const ev = parseSseFrame(frame);
        if (ev) onEvent(ev);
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

/**
 * Parse SSE frames out of a streaming text chunk. Returns one entry
 * per complete frame found. Partial frames are dropped — the
 * downstream caller pieces things together via the assistantText
 * accumulator, which is OK because chunks usually align to frame
 * boundaries on small Anthropic deltas. If we observe missed events
 * in production, switch this to a buffered parser.
 */
function parseSseChunks(text: string): Array<{ event: string; data: string }> {
  const out: Array<{ event: string; data: string }> = [];
  for (const block of text.split('\n\n')) {
    if (!block.trim()) continue;
    let event = 'message';
    let data: string | null = null;
    for (const line of block.split('\n')) {
      if (line.startsWith('event: ')) event = line.slice(7).trim();
      else if (line.startsWith('data: ')) data = (data ?? '') + line.slice(6);
    }
    if (data !== null) out.push({ event, data });
  }
  return out;
}
