'use client';

import { ReactQueryDevtools } from '@tanstack/react-query-devtools';

/**
 * Thin wrapper around ReactQueryDevtools so QueryProvider can pull it
 * in via next/dynamic with ssr:false. This guarantees:
 *
 *  1. The devtools package is never bundled into the server payload.
 *  2. It only mounts client-side AFTER QueryClientProvider has rendered,
 *     which avoids the "No QueryClient set" error that can occur when
 *     Turbopack + chunking causes a React context instance mismatch
 *     during the same render frame.
 *
 * No props — `initialIsOpen={false}` is the only knob we need today.
 */
export function QueryDevtools() {
  return <ReactQueryDevtools initialIsOpen={false} />;
}
