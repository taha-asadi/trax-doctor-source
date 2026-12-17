'use client';

import { useState } from 'react';

import { createClient } from '@/lib/supabase/client';

import styles from './OAuthButton.module.css';

type OAuthProvider = 'google' | 'apple';

export interface OAuthButtonProps {
  provider: OAuthProvider;
  /** Visible label. "Continue with Google" on signin; "Sign up with Google" on signup. */
  label: string;
  /** Optional `?next=` to round-trip through the callback for deep-links. */
  next?: string;
  /** Optional `?source=` to round-trip (e.g., "landing-cta"). */
  source?: string;
  /** Force-disable the button (used for Apple until we have a developer account). */
  disabled?: boolean;
  /** Tooltip shown when disabled. */
  disabledHint?: string;
}

const GoogleIcon = (
  <svg viewBox="0 0 24 24" aria-hidden="true">
    <path
      d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"
      fill="#4285F4"
    />
    <path
      d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"
      fill="#34A853"
    />
    <path
      d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z"
      fill="#FBBC05"
    />
    <path
      d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z"
      fill="#EA4335"
    />
  </svg>
);

const AppleIcon = (
  <svg viewBox="0 0 24 24" aria-hidden="true">
    <path
      d="M17.05 20.28c-.98.95-2.05.8-3.08.35-1.09-.46-2.09-.48-3.24 0-1.44.62-2.2.44-3.06-.35C2.79 15.25 3.51 7.59 9.05 7.31c1.35.07 2.29.74 3.08.8 1.18-.24 2.31-.93 3.57-.84 1.51.12 2.65.72 3.4 1.8-3.12 1.87-2.38 5.98.48 7.13-.57 1.5-1.31 2.99-2.54 4.09zM12.03 7.25c-.15-2.23 1.66-4.07 3.74-4.25.29 2.58-2.34 4.5-3.74 4.25z"
      fill="#ffffff"
    />
  </svg>
);

/**
 * OAuth provider sign-in button. Google triggers Supabase's PKCE flow
 * via signInWithOAuth(); Apple is rendered disabled with a "Coming soon"
 * tooltip per the Phase 2 brief (Apple Developer account deferred).
 *
 * The `next` + `source` props become query params on the post-callback
 * redirect URL so we can route deep-links and capture landing intent
 * across the OAuth bounce.
 */
export function OAuthButton({
  provider,
  label,
  next,
  source,
  disabled,
  disabledHint,
}: OAuthButtonProps) {
  const [busy, setBusy] = useState(false);
  const isDisabled = disabled || busy;

  const onClick = async () => {
    if (isDisabled) return;
    setBusy(true);
    const supabase = createClient();
    const redirectUrl = new URL('/auth/callback', window.location.origin);
    if (next) redirectUrl.searchParams.set('next', next);
    if (source) redirectUrl.searchParams.set('source', source);

    const { error } = await supabase.auth.signInWithOAuth({
      provider,
      options: { redirectTo: redirectUrl.toString() },
    });
    if (error) {
      // signInWithOAuth normally navigates away; on error stay put and
      // let the user retry. A toast system lands in Phase 8.
      setBusy(false);
      console.error('OAuth signIn error', error);
    }
    // No setBusy(false) on success — the browser is navigating to Google.
  };

  return (
    <button
      type="button"
      className={`${styles.button} ${styles[provider]}`}
      onClick={onClick}
      disabled={isDisabled}
      // `title` provides the native tooltip on hover/focus when disabled.
      title={disabled && disabledHint ? disabledHint : undefined}
      aria-disabled={isDisabled}
    >
      {provider === 'google' ? GoogleIcon : AppleIcon}
      <span>{label}</span>
      {disabled && disabledHint ? <span className={styles.badge}>Coming soon</span> : null}
    </button>
  );
}
