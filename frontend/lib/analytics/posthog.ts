/**
 * PostHog analytics wrapper.
 *
 * Phase 0 scope (defined in the Phase 0 brief):
 *   - page_view              (auto)
 *   - sign_up
 *   - analysis_completed
 *   - subscription_started
 *   - subscription_cancelled
 *
 * The full event taxonomy lands in Phase 8. For now we keep the surface
 * small so we don't bake in event names we'll regret.
 *
 * IMPORTANT: this module must only run in the browser. Call init() once
 * from a 'use client' component near the root layout.
 */

import posthog from 'posthog-js';

let initialized = false;

export function initPostHog(): void {
  if (typeof window === 'undefined') return;
  if (initialized) return;

  const apiKey = process.env.NEXT_PUBLIC_POSTHOG_KEY;
  const apiHost = process.env.NEXT_PUBLIC_POSTHOG_HOST ?? 'https://us.i.posthog.com';

  if (!apiKey) {
    // Phase 0 placeholder env — skip init silently.
    return;
  }

  posthog.init(apiKey, {
    api_host: apiHost,
    capture_pageview: 'history_change',
    capture_pageleave: true,
    person_profiles: 'identified_only',
    autocapture: false,
    disable_session_recording: true,
  });

  initialized = true;
}

/** Phase 0 named events. Keep this list small and stable until Phase 8. */
export const events = {
  signUp(properties?: { method?: 'google' | 'apple' | 'magic_link' }): void {
    if (typeof window === 'undefined') return;
    posthog.capture('sign_up', properties ?? {});
  },

  analysisCompleted(properties: {
    analysis_id: string;
    file_type: string;
    duration_seconds: number;
    overall_score?: number;
  }): void {
    if (typeof window === 'undefined') return;
    posthog.capture('analysis_completed', properties);
  },

  subscriptionStarted(properties?: { plan?: 'pro_monthly'; trial?: boolean }): void {
    if (typeof window === 'undefined') return;
    posthog.capture('subscription_started', properties ?? {});
  },

  subscriptionCancelled(properties?: { reason?: string }): void {
    if (typeof window === 'undefined') return;
    posthog.capture('subscription_cancelled', properties ?? {});
  },
} as const;

/** Attach a user identity. Call after successful sign-in. */
export function identify(userId: string, traits?: Record<string, unknown>): void {
  if (typeof window === 'undefined') return;
  if (!initialized) return;
  posthog.identify(userId, traits);
}

/** Clear identity. Call on sign-out. */
export function reset(): void {
  if (typeof window === 'undefined') return;
  if (!initialized) return;
  posthog.reset();
}
