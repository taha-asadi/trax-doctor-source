'use client';

import { useRouter } from 'next/navigation';
import { useState } from 'react';

import { createClient } from '@/lib/supabase/client';

import styles from './MagicLinkForm.module.css';

export interface MagicLinkFormProps {
  /** Button label changes between signin ("Email me a magic link") and signup ("Sign up with email"). */
  buttonLabel: string;
  /** Optional `?next=` propagated to the callback redirect. */
  next?: string;
  /** Optional `?source=` propagated to the callback redirect. */
  source?: string;
}

/**
 * Email magic-link form. Calls supabase.auth.signInWithOtp with a
 * redirectTo that points at /auth/callback (carrying next/source
 * params). On success, routes to /magic-sent with the email in the
 * query string so the confirmation page can display it.
 */
export function MagicLinkForm({ buttonLabel, next, source }: MagicLinkFormProps) {
  const router = useRouter();
  const [email, setEmail] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (busy || !email) return;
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
        // The handle_new_user trigger creates the profile row on first
        // sign-up; shouldCreateUser=true is Supabase's default, kept
        // explicit here for clarity.
        shouldCreateUser: true,
      },
    });

    if (otpError) {
      setBusy(false);
      setError(otpError.message);
      return;
    }

    // Hand off to the confirmation page; carry the email so it can show
    // "we sent a link to <email>".
    const params = new URLSearchParams({ email });
    if (next) params.set('next', next);
    if (source) params.set('source', source);
    router.push(`/magic-sent?${params.toString()}`);
  };

  return (
    <form className={styles.form} onSubmit={onSubmit}>
      <input
        type="email"
        inputMode="email"
        autoComplete="email"
        className={styles.input}
        placeholder="your@email.com"
        value={email}
        onChange={(e) => setEmail(e.target.value)}
        required
        disabled={busy}
        aria-label="Email address"
      />
      <button type="submit" className={styles.submit} disabled={busy || !email}>
        <svg
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          aria-hidden="true"
        >
          <path d="M22 2L11 13M22 2l-7 20-4-9-9-4 20-7z" />
        </svg>
        {busy ? 'Sending…' : buttonLabel}
      </button>
      {error ? <div className={styles.error}>{error}</div> : null}
    </form>
  );
}
