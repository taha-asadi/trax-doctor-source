'use client';

import { forwardRef, useEffect, useImperativeHandle, useRef, useState } from 'react';

import styles from './ChatInterface.module.css';

export interface ChatMessage {
  role: 'user' | 'assistant';
  content: string;
  created_at?: string;
}

export interface ChatInterfaceHandle {
  /** Smooth-scroll the input into view and focus it. Used by the
   *  "Ask anything" button so producers know where to type. */
  focusInput: () => void;
}

interface ChatInterfaceProps {
  /** Persisted conversation history. The orchestrator hydrates this
   *  from the row's chat_history and appends new turns as they
   *  complete. */
  history: ChatMessage[];
  /** Disabled flag — true while the verdict hasn't landed yet. */
  disabled?: boolean;
  /** Send a new user message. Returns a streaming reader that yields
   *  text deltas as Claude produces them. The orchestrator owns the
   *  network call so we don't bake URL details into this component. */
  onSend: (message: string) => Promise<ReadableStream<string> | null>;
  /** Optional placeholder override (e.g. "Verdict loading…" while
   *  disabled). */
  placeholder?: string;
  /** Optional first-message hint when history is empty + not disabled. */
  emptyHint?: string;
  /** Expand/collapse toggle state. Desktop-only — undefined hides the
   *  toggle button. Parent (LiveBuddyView) owns the state since it
   *  has to apply the layout class to the grid container. */
  expanded?: boolean;
  /** Called when the producer clicks the expand/collapse button.
   *  Required when `expanded` is provided. */
  onToggleExpand?: () => void;
  /** Called when the producer clicks the clear-chat button and
   *  confirms. Should clear the persisted chat_history and reset the
   *  local history to []. Undefined hides the button. */
  onClearChat?: () => Promise<void> | void;
}

/**
 * Always-visible chat below the action buttons. Renders the
 * conversation history above an input that's always rendered (per
 * spec). While disabled (verdict not yet ready), the input is
 * read-only with a "Verdict loading…" placeholder.
 *
 * Streaming behavior: the orchestrator returns a ReadableStream of
 * text deltas. We tee that into local state so the assistant message
 * grows in real time, then commit it to history when the stream
 * closes. A pending user/assistant turn pair is kept in local state
 * during the stream; on completion the orchestrator's history prop
 * takes over (avoiding a flicker / double-render).
 */
export const ChatInterface = forwardRef<ChatInterfaceHandle, ChatInterfaceProps>(
  function ChatInterface(
    {
      history,
      disabled = false,
      onSend,
      placeholder,
      emptyHint = 'Ask anything about your track. I know it well.',
      expanded,
      onToggleExpand,
      onClearChat,
    },
    ref,
  ) {
    const [input, setInput] = useState('');
    const [streaming, setStreaming] = useState(false);
    const [pendingUser, setPendingUser] = useState<string | null>(null);
    const [pendingAssistant, setPendingAssistant] = useState<string>('');
    const [error, setError] = useState<string | null>(null);
    const [clearOpen, setClearOpen] = useState(false);
    const [clearing, setClearing] = useState(false);

    const inputRef = useRef<HTMLTextAreaElement | null>(null);
    const scrollRef = useRef<HTMLDivElement | null>(null);

    useImperativeHandle(ref, () => ({
      focusInput: () => {
        const el = inputRef.current;
        if (!el) return;
        el.scrollIntoView({ behavior: 'smooth', block: 'center' });
        el.focus();
      },
    }));

    // Auto-scroll to bottom when history or pending turn changes.
    useEffect(() => {
      const el = scrollRef.current;
      if (!el) return;
      el.scrollTop = el.scrollHeight;
    }, [history, pendingAssistant, pendingUser]);

    const submit = async () => {
      const trimmed = input.trim();
      if (!trimmed || disabled || streaming) return;
      setError(null);
      setPendingUser(trimmed);
      setPendingAssistant('');
      setInput('');
      setStreaming(true);

      try {
        const stream = await onSend(trimmed);
        if (!stream) {
          throw new Error('No response from chat backend.');
        }
        const reader = stream.getReader();
        while (true) {
          const { value, done } = await reader.read();
          if (done) break;
          if (value) setPendingAssistant((prev) => prev + value);
        }
      } catch (e) {
        const m = e instanceof Error ? e.message : String(e);
        setError(m);
      } finally {
        setStreaming(false);
        // Clear the pending turn — the orchestrator should have
        // updated `history` to include it by now. If it hasn't (e.g.
        // an error mid-stream), the pendingAssistant text is lost on
        // purpose so we don't render half-formed replies.
        setPendingUser(null);
        setPendingAssistant('');
      }
    };

    const handleKey = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
      if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        void submit();
      }
    };

    const showEmptyHint = history.length === 0 && !streaming && !pendingUser && !disabled;

    const handleClear = async () => {
      if (!onClearChat || clearing) return;
      setClearing(true);
      try {
        await onClearChat();
        setClearOpen(false);
      } finally {
        setClearing(false);
      }
    };

    return (
      <section className={styles.section} aria-label="Chat with TRAX">
        <header className={styles.header}>
          <div className={styles.eyebrow}>ASK TRAX</div>
          <div className={styles.headerActions}>
            {onClearChat && history.length > 0 ? (
              <button
                type="button"
                className={styles.iconBtn}
                onClick={() => setClearOpen(true)}
                aria-label="Clear chat"
                title="Clear chat"
              >
                <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <polyline points="3 6 5 6 21 6" />
                  <path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6" />
                  <path d="M10 11v6M14 11v6" />
                  <path d="M9 6V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2" />
                </svg>
              </button>
            ) : null}
            {typeof expanded === 'boolean' && onToggleExpand ? (
              <button
                type="button"
                className={styles.iconBtn}
                onClick={onToggleExpand}
                aria-label={expanded ? 'Reduce chat' : 'Expand chat'}
                title={expanded ? 'Reduce chat' : 'Expand chat'}
              >
                {expanded ? (
                  // Reduce — arrows pointing inward
                  <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                    <polyline points="9 3 9 9 3 9" />
                    <polyline points="21 9 15 9 15 3" />
                    <polyline points="3 15 9 15 9 21" />
                    <polyline points="15 21 15 15 21 15" />
                  </svg>
                ) : (
                  // Expand — arrows pointing outward
                  <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                    <polyline points="3 9 3 3 9 3" />
                    <polyline points="15 3 21 3 21 9" />
                    <polyline points="21 15 21 21 15 21" />
                    <polyline points="9 21 3 21 3 15" />
                  </svg>
                )}
              </button>
            ) : null}
          </div>
        </header>

        <div
          ref={scrollRef}
          className={`${styles.scroller} ${showEmptyHint ? styles.scrollerCompact : ''}`}
        >
          {showEmptyHint ? (
            <div className={styles.emptyHint}>{emptyHint}</div>
          ) : null}

          {history.map((m, i) => (
            <Bubble key={i} role={m.role} content={m.content} />
          ))}

          {pendingUser ? <Bubble role="user" content={pendingUser} /> : null}
          {streaming ? (
            <Bubble
              role="assistant"
              content={pendingAssistant}
              streaming={!pendingAssistant}
            />
          ) : null}

          {error ? <div className={styles.error}>Error: {error}</div> : null}
        </div>

        <div className={styles.composer}>
          <textarea
            ref={inputRef}
            className={styles.textarea}
            placeholder={
              placeholder ??
              (disabled ? 'Verdict loading…' : 'Type your question…')
            }
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKey}
            disabled={disabled || streaming}
            rows={2}
          />
          <button
            type="button"
            className={`${styles.sendBtn} ${
              !disabled && !streaming && input.trim().length === 0 && history.length === 0
                ? styles.sendBtnIdlePulse
                : ''
            }`}
            onClick={submit}
            disabled={disabled || streaming || input.trim().length === 0}
            aria-label="Send message"
          >
            {streaming ? '…' : 'Send'}
          </button>
        </div>

        {/* Clear-chat confirmation modal. Renders inside the section so
            it's scoped to the chat (not a global modal). */}
        {clearOpen ? (
          <div
            className={styles.clearOverlay}
            role="dialog"
            aria-modal="true"
            onClick={() => !clearing && setClearOpen(false)}
          >
            <div
              className={styles.clearModal}
              onClick={(e) => e.stopPropagation()}
            >
              <h3 className={styles.clearTitle}>Clear this conversation?</h3>
              <p className={styles.clearBody}>
                The chat history for this analysis will be permanently deleted.
                This can&apos;t be undone.
              </p>
              <div className={styles.clearActions}>
                <button
                  type="button"
                  className={styles.clearCancel}
                  onClick={() => setClearOpen(false)}
                  disabled={clearing}
                >
                  Cancel
                </button>
                <button
                  type="button"
                  className={styles.clearConfirm}
                  onClick={handleClear}
                  disabled={clearing}
                >
                  {clearing ? 'Clearing…' : 'Clear chat'}
                </button>
              </div>
            </div>
          </div>
        ) : null}
      </section>
    );
  },
);

interface BubbleProps {
  role: 'user' | 'assistant';
  content: string;
  streaming?: boolean;
}

function Bubble({ role, content, streaming = false }: BubbleProps) {
  return (
    <div className={`${styles.bubbleRow} ${styles[`bubbleRow_${role}`]}`}>
      <div className={`${styles.bubble} ${styles[`bubble_${role}`]}`}>
        {content}
        {streaming ? <span className={styles.cursor} aria-hidden="true" /> : null}
      </div>
    </div>
  );
}
