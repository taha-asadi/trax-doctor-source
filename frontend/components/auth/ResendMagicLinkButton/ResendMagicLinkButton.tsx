'use client';

import { useState } from 'react';

import { createClient } from '@/lib/supabase/client';

import styles from './ResendMagicLinkButton.module.css';

interface ResendMagicLinkButtonProps {
  email?: string;
  next?: string;
  source?: string;
}

/**
 * "Didn't get it? Resend" button on the magic-sent confirmation page.
 *
 * Calls signInWithOtp again with the same email — Supabase rate-limits
 * this server-side (default 4/hour, bumped to 30/hour in dev). The
 * button flips to a "Sent again" state for 3s after each click.
 */
export function ResendMagicLinkButton({ email, next, source }: ResendMagicLinkButtonProps) {
  const [busy, setBusy] = useState(false);
  const [sent, setSent] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const onClick = async () => {
    if (!email || busy) return;
    setBusy(true);
    setError(null);

    const supabase = createClient();
    const redirectUrl = new URL('/auth/callback', window.location.origin);
    if (next) redirectUrl.searchParams.set('next', next);
    if (source) redirectUrl.searchParams.set('source', source);

    const { error: otpError } = await supabase.auth.signInWithOtp({
      email,
      options: {
        emailRedirectTo: redirectUrl.toString(),
        shouldCreateUser: true,
      },
    });

    setBusy(false);
    if (otpError) {
      setError(otpError.message);
      return;
    }

    setSent(true);
    window.setTimeout(() => setSent(false), 3000);
  };

  if (!email) return null;

  return (
    <>
      <button type="button" className={styles.button} onClick={onClick} disabled={busy || sent}>
        <svg
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          aria-hidden="true"
        >
          <polyline points="23 4 23 10 17 10" />
          <polyline points="1 20 1 14 7 14" />
          <path d="M3.51 9a9 9 0 0 1 14.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0 0 20.49 15" />
        </svg>
        {sent ? 'Sent again ✓' : busy ? 'Sending…' : "Didn't get it? Resend"}
      </button>
      {error ? <div className={styles.error}>{error}</div> : null}
    </>
  );
}
