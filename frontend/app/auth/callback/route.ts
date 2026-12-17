import { NextResponse, type NextRequest } from 'next/server';

import { createClient } from '@/lib/supabase/server';

/**
 * OAuth + magic-link callback.
 *
 * Both Google OAuth and the email magic link redirect here with a `code`
 * query param (PKCE flow via @supabase/ssr). We exchange it for a
 * session, then redirect to the post-auth destination.
 *
 * Routing rules:
 *   - `?next=` is honored if it points to a same-origin path. Used when
 *     the user was redirected here from middleware (deep-link rescue).
 *   - `?source=` is preserved on the destination URL so the landing page
 *     can mark "first analysis is free" affordances if applicable.
 *   - Default destination: /upload.
 *
 * On any exchange error we route to /signin?error=callback so the auth
 * page can show a generic "couldn't sign you in, try again" message.
 */
export async function GET(request: NextRequest) {
  const url = new URL(request.url);
  const code = url.searchParams.get('code');
  const next = url.searchParams.get('next');
  const source = url.searchParams.get('source');

  if (!code) {
    return NextResponse.redirect(new URL('/signin?error=missing_code', request.url));
  }

  const supabase = await createClient();
  const { error } = await supabase.auth.exchangeCodeForSession(code);
  if (error) {
    return NextResponse.redirect(new URL('/signin?error=callback', request.url));
  }

  // Pick the post-auth destination. Same-origin only.
  const destination = next && next.startsWith('/') ? next : '/upload';
  const final = new URL(destination, request.url);
  if (source) {
    final.searchParams.set('source', source);
  }
  return NextResponse.redirect(final);
}
