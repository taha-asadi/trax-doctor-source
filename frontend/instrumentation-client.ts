/**
 * Client-side Sentry init. Runs in the browser as part of the Next.js
 * client bootstrap.
 *
 * Phase 0 ships minimal config: error capture + low-sample tracing.
 * Replay + breadcrumbs + user context land in Phase 2 (after auth wires up).
 */

import * as Sentry from '@sentry/nextjs';

const dsn = process.env.NEXT_PUBLIC_SENTRY_DSN;

if (dsn) {
  Sentry.init({
    dsn,
    tracesSampleRate: 0.1,
    environment: process.env.NODE_ENV,

    // BrowserTracing requires the integration to be added explicitly in v8.
    // We keep it off for now to minimize bundle size; turn back on in
    // Phase 8 when we build the full event taxonomy.
    integrations: [],
  });
}

// Sentry v9 exposes captureRouterTransitionStart for the App Router; v8
// (our pinned version) doesn't. When we bump Sentry, re-export it:
//   export const onRouterTransitionStart = Sentry.captureRouterTransitionStart;
