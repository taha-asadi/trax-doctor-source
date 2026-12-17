'use client';

import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import dynamic from 'next/dynamic';
import { useState } from 'react';

// Lazy-load the devtools shell on the client only. ssr:false keeps the
// package out of the server bundle and out of the initial client chunk —
// it also defers mounting until after QueryClientProvider has rendered,
// which sidesteps the React context instance mismatch that surfaced as
// "No QueryClient set" under Turbopack chunking.
const QueryDevtools = dynamic(() => import('./QueryDevtools').then((m) => m.QueryDevtools), {
  ssr: false,
});

/**
 * TanStack Query root. Created once per browser session via useState so
 * the QueryClient doesn't get recreated on every render. Devtools mount
 * only when NEXT_PUBLIC_DEV_FIXTURES === 'true', and only on the client.
 */
export function QueryProvider({ children }: { children: React.ReactNode }) {
  const [client] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            // Auth + profile data is small and read-often. 30s stale keeps
            // the UI snappy while still picking up tier changes shortly
            // after a Stripe webhook lands.
            staleTime: 30_000,
            refetchOnWindowFocus: false,
            retry: 1,
          },
        },
      }),
  );

  const showDevtools = process.env.NEXT_PUBLIC_DEV_FIXTURES === 'true';

  return (
    <QueryClientProvider client={client}>
      {children}
      {showDevtools ? <QueryDevtools /> : null}
    </QueryClientProvider>
  );
}
