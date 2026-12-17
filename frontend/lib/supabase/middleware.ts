/**
 * Session refresh + route protection middleware.
 *
 * Called from the root middleware.ts on every request. One getUser() per
 * request handles three things:
 *   1. Refresh the access token cookie if it's near expiry.
 *   2. Redirect unauthenticated users away from protected routes.
 *   3. Redirect authenticated users away from the auth pages.
 *
 * Public routes (landing, /share/[id], /maintenance, errors) fall through
 * with just the session refresh.
 */

import { createServerClient, type CookieOptions } from '@supabase/ssr';
import { NextResponse, type NextRequest } from 'next/server';

import type { Database } from './types';

type CookieToSet = { name: string; value: string; options: CookieOptions };

const PROTECTED_PREFIXES = ['/upload', '/analyses', '/account', '/processing', '/limit'] as const;

const AUTH_PAGE_PREFIXES = ['/signin', '/signup', '/magic-sent'] as const;

function startsWithAny(pathname: string, prefixes: readonly string[]): boolean {
  return prefixes.some((p) => pathname === p || pathname.startsWith(`${p}/`));
}

export async function updateSession(request: NextRequest): Promise<NextResponse> {
  let response = NextResponse.next({ request });

  const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
  const anonKey = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;

  // If Supabase isn't configured (e.g. CI without secrets), let traffic
  // through unprotected. Production deploys must set these.
  if (!url || !anonKey) {
    return response;
  }

  const supabase = createServerClient<Database>(url, anonKey, {
    cookies: {
      getAll() {
        return request.cookies.getAll();
      },
      setAll(cookiesToSet: CookieToSet[]) {
        for (const { name, value } of cookiesToSet) {
          request.cookies.set(name, value);
        }
        response = NextResponse.next({ request });
        for (const { name, value, options } of cookiesToSet) {
          response.cookies.set(name, value, options);
        }
      },
    },
  });

  // One canonical fetch — refreshes the session cookie as a side effect.
  // Errors are non-fatal; a missing/invalid session just means the user
  // is unauthenticated (which the redirect logic below handles).
  const {
    data: { user },
  } = await supabase.auth.getUser().catch(() => ({ data: { user: null } }));

  const { pathname, search } = request.nextUrl;
  const requiresAuth = startsWithAny(pathname, PROTECTED_PREFIXES);
  const isAuthPage = startsWithAny(pathname, AUTH_PAGE_PREFIXES);

  if (requiresAuth && !user) {
    // Send the unauthenticated user to /signin and remember where they
    // were headed so the auth flow can return them after sign-in.
    const redirectUrl = new URL('/signin', request.url);
    redirectUrl.searchParams.set('next', `${pathname}${search}`);
    return NextResponse.redirect(redirectUrl);
  }

  if (isAuthPage && user) {
    // Authenticated user landed on /signin or /signup — push them onward.
    // Preserve a ?next= if present so deep-links survive the bounce.
    const next = request.nextUrl.searchParams.get('next');
    const destination = next && next.startsWith('/') ? next : '/upload';
    return NextResponse.redirect(new URL(destination, request.url));
  }

  return response;
}
