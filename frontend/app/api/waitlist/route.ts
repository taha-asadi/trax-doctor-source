/**
 * POST /api/waitlist
 *
 * Public endpoint for waitlist signups. Auth-optional — both anon and
 * signed-in producers can submit. When the caller is signed in, we
 * stamp the row with user_id so we can show "you're on the list" UI
 * later. analysis_id is stamped when the signup came from a specific
 * analysis page (so outreach knows the producer's session context).
 *
 * Body: { email: string, source?: string, analysis_id?: string }
 */

import { NextResponse, type NextRequest } from 'next/server';

import { createClient } from '@/lib/supabase/server';

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export async function POST(request: NextRequest) {
  let body: { email?: string; source?: string; analysis_id?: string };
  try {
    body = await request.json();
  } catch {
    return NextResponse.json({ error: 'invalid_body' }, { status: 400 });
  }

  const email = (body.email ?? '').trim().toLowerCase();
  if (!email || !EMAIL_RE.test(email)) {
    return NextResponse.json({ error: 'invalid_email' }, { status: 400 });
  }
  const source = (body.source ?? '').trim().slice(0, 64) || null;
  const analysisId =
    body.analysis_id && UUID_RE.test(body.analysis_id) ? body.analysis_id : null;

  const supabase = await createClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();

  const insert = {
    email,
    source,
    user_id: user?.id ?? null,
    analysis_id: analysisId,
  };

  const { error } = await supabase
    .from('waitlist')
    .insert(insert as never);

  if (error) {
    return NextResponse.json(
      { error: 'db_error', detail: error.message },
      { status: 500 },
    );
  }

  return NextResponse.json({ ok: true });
}
