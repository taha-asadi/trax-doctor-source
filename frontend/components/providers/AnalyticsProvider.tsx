'use client';

import { useEffect } from 'react';

import { initPostHog } from '@/lib/analytics/posthog';

/**
 * Mounts once in the root layout. Initializes PostHog on the client.
 * If NEXT_PUBLIC_POSTHOG_KEY isn't set, init is a no-op (see lib/analytics/posthog.ts).
 */
export function AnalyticsProvider({ children }: { children: React.ReactNode }) {
  useEffect(() => {
    initPostHog();
  }, []);

  return <>{children}</>;
}
