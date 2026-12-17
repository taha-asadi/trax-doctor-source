/**
 * Browser-side Supabase client.
 *
 * Use this in client components or browser-only code paths. The session is
 * managed via cookies + localStorage; the @supabase/ssr package wires the
 * cookie handling so SSR + browser stay in sync.
 */

import { createBrowserClient } from '@supabase/ssr';

import type { Database } from './types';

export function createClient() {
  const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
  const anonKey = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;

  if (!url || !anonKey) {
    throw new Error(
      'Missing Supabase env vars (NEXT_PUBLIC_SUPABASE_URL or NEXT_PUBLIC_SUPABASE_ANON_KEY). Add them to .env.local; see .env.example.',
    );
  }

  return createBrowserClient<Database>(url, anonKey);
}
