/**
 * Server-side Supabase client for use in Server Components and Route Handlers.
 *
 * Reads/writes the session cookie via Next.js's cookies() store. The
 * createServerClient factory below is async (cookies() is async in Next 15).
 */

import { createServerClient, type CookieOptions } from '@supabase/ssr';
import { cookies } from 'next/headers';

import type { Database } from './types';

type CookieToSet = { name: string; value: string; options: CookieOptions };

export async function createClient() {
  const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
  const anonKey = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;

  if (!url || !anonKey) {
    throw new Error(
      'Missing Supabase env vars (NEXT_PUBLIC_SUPABASE_URL or NEXT_PUBLIC_SUPABASE_ANON_KEY). Add them to .env.local; see .env.example.',
    );
  }

  const cookieStore = await cookies();

  return createServerClient<Database>(url, anonKey, {
    cookies: {
      getAll() {
        return cookieStore.getAll();
      },
      setAll(cookiesToSet: CookieToSet[]) {
        try {
          for (const { name, value, options } of cookiesToSet) {
            cookieStore.set(name, value, options);
          }
        } catch {
          // The setAll callback is called from a Server Component when the
          // session is refreshed. Server Components can't mutate cookies;
          // the refresh happens in middleware (see lib/supabase/middleware.ts).
        }
      },
    },
  });
}
