'use client';

import { useEffect, useRef, useState } from 'react';

import styles from './StudioWaitlistModal.module.css';

interface StudioWaitlistModalProps {
  /** When true, the modal is mounted and visible. Toggle false to
   *  unmount with a fade. */
  open: boolean;
  /** Close handler (overlay click, ESC, close button, post-submit). */
  onClose: () => void;
  /** Optional analysis id to attribute the signup to. Captured into
   *  the waitlist row so outreach knows the producer's session context. */
  analysisId?: string;
  /** Source tag — distinguishes which surface produced the signup. */
  source?: string;
}

/**
 * Studio waitlist modal — opens when a producer clicks "Adapt to a
 * template" (Studio tier not yet built). Email + Submit. On success,
 * shows a confirmation message and auto-closes after a short delay.
 *
 * Auth-agnostic — both anon and signed-in producers can sign up. The
 * /api/waitlist endpoint stamps the row with the signed-in user_id
 * when present.
 */
export function StudioWaitlistModal({
  open,
  onClose,
  analysisId,
  source = 'studio_modal',
}: StudioWaitlistModalProps) {
  const [email, setEmail] = useState('');
  const [status, setStatus] = useState<'idle' | 'submitting' | 'success' | 'error'>(
    'idle',
  );
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const emailRef = useRef<HTMLInputElement | null>(null);

  // Focus the email input on open. Reset state on each open so a
  // previous error doesn't linger between visits.
  useEffect(() => {
    if (open) {
      setStatus('idle');
      setErrorMsg(null);
      setEmail('');
      // Defer to next frame so the input is mounted.
      requestAnimationFrame(() => emailRef.current?.focus());
    }
  }, [open]);

  // Close on Escape.
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  if (!open) return null;

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = email.trim();
    if (!trimmed) return;
    setStatus('submitting');
    setErrorMsg(null);
    try {
      const res = await fetch('/api/waitlist', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'same-origin',
        body: JSON.stringify({
          email: trimmed,
          source,
          analysis_id: analysisId,
        }),
      });
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new Error(
          (body as { detail?: string; error?: string }).detail ??
            (body as { error?: string }).error ??
            `Request failed (${res.status})`,
        );
      }
      setStatus('success');
      // Auto-close after a brief celebration.
      window.setTimeout(() => onClose(), 1800);
    } catch (err) {
      const m = err instanceof Error ? err.message : String(err);
      setErrorMsg(m);
      setStatus('error');
    }
  };

  return (
    <div
      className={styles.overlay}
      role="dialog"
      aria-modal="true"
      aria-labelledby="studio-modal-title"
      onClick={onClose}
    >
      <div className={styles.modal} onClick={(e) => e.stopPropagation()}>
        <button
          type="button"
          className={styles.closeBtn}
          onClick={onClose}
          aria-label="Close"
        >
          ×
        </button>

        <div className={styles.eyebrow}>STUDIO — COMING SOON</div>
        <h2 id="studio-modal-title" className={styles.title}>
          Drop in your ideas. Get a near-finished session back.
        </h2>
        <p className={styles.body}>
          Studio is the next chapter — drop a rough .als into a producer
          template (Lange-style progressive, Joris Voorn-style melodic,
          etc.) and TRAX adapts the arrangement, mix prep, and signature
          choices to fit the template. Not generated. Adapted from your
          ideas.
        </p>

        {status === 'success' ? (
          <div className={styles.success}>
            <strong>You&apos;re on the list.</strong> We&apos;ll email you when Studio
            opens for early access.
          </div>
        ) : (
          <form className={styles.form} onSubmit={submit} noValidate>
            <input
              ref={emailRef}
              type="email"
              className={styles.emailInput}
              placeholder="your@email.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
              autoComplete="email"
            />
            <button
              type="submit"
              className={styles.submitBtn}
              disabled={status === 'submitting' || email.trim().length === 0}
            >
              {status === 'submitting' ? 'Joining…' : 'Join waitlist'}
            </button>
          </form>
        )}

        {status === 'error' && errorMsg ? (
          <div className={styles.errorBanner}>
            Couldn&apos;t add you to the list: {errorMsg}
          </div>
        ) : null}

        <p className={styles.footnote}>
          No spam. One email when Studio opens. Unsubscribe anytime.
        </p>
      </div>
    </div>
  );
}
