/**
 * Root middleware. Phase 0 just refreshes the Supabase session.
 * Phase 2 adds route protection (redirect to /signin for app routes,
 * redirect to /upload when already authenticated and visiting /signin).
 */

import type { NextRequest } from 'next/server';

import { updateSession } from '@/lib/supabase/middleware';

export async function middleware(request: NextRequest) {
  return updateSession(request);
}

export const config = {
  matcher: [
    // Skip Next.js internals + common static assets.
    '/((?!_next/static|_next/image|favicon.ico|fonts/|.*\\.(?:svg|png|jpg|jpeg|gif|webp|woff2?)$).*)',
  ],
};
