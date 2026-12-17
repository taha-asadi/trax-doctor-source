/**
 * Next.js Instrumentation hook — runs once when the server starts.
 *
 * We use it to initialize Sentry. Phase 0 ships a minimal config that
 * captures unhandled exceptions on both server and edge runtimes. Tracing
 * and performance monitoring are enabled but at low sample rates so we
 * don't burn quota before we have real traffic.
 *
 * If NEXT_PUBLIC_SENTRY_DSN is not configured (Phase 0 placeholder env),
 * Sentry init is skipped silently.
 */

import * as Sentry from '@sentry/nextjs';

export async function register() {
  const dsn = process.env.NEXT_PUBLIC_SENTRY_DSN;
  if (!dsn) {
    return;
  }

  if (process.env.NEXT_RUNTIME === 'nodejs') {
    Sentry.init({
      dsn,
      tracesSampleRate: 0.1,
      environment: process.env.NODE_ENV,
    });
  }

  if (process.env.NEXT_RUNTIME === 'edge') {
    Sentry.init({
      dsn,
      tracesSampleRate: 0.1,
      environment: process.env.NODE_ENV,
    });
  }
}

export const onRequestError = Sentry.captureRequestError;
