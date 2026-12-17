/**
 * GET /api/user/usage[?analysis_id=<uuid>]
 *
 * Returns the caller's current subscription tier + usage snapshot.
 * Performs lazy cycle-reset: if profiles.month_reset_at is in the
 * past, resets analyses_this_month to 0 and bumps month_reset_at by
 * one month. No cron required.
 *
 * Response shape mirrors UsageSnapshot in lib/tier/limits.ts.
 */

import { NextResponse, type NextRequest } from 'next/server';

import {
  TIER_LIMITS,
  resolveTier,
  type UsageSnapshot,
} from '@/lib/tier/limits';
import { createClient } from '@/lib/supabase/server';
import type { AnalysesRow } from '@/lib/supabase/types';

const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

interface ProfileSlice {
  id: string;
  tier: string | null;
  analyses_this_month: number | null;
  month_reset_at: string | null;
}

export async function GET(request: NextRequest) {
  const supabase = await createClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();
  if (!user) {
    return NextResponse.json({ error: 'unauthorized' }, { status: 401 });
  }

  const { data: profile, error } = await supabase
    .from('profiles')
    .select('id, tier, analyses_this_month, month_reset_at')
    .eq('id', user.id)
    .maybeSingle<ProfileSlice>();
  if (error) {
    return NextResponse.json(
      { error: 'db_error', detail: error.message },
      { status: 500 },
    );
  }
  if (!profile) {
    return NextResponse.json({ error: 'profile_not_found' }, { status: 404 });
  }

  // Lazy cycle reset. If the recorded reset moment is in the past,
  // zero the counter + bump the reset moment forward by one month.
  // Running this on every read avoids a cron job — and the same
  // user can't race against themselves enough for a stale read to
  // matter (worst case: one extra request reads pre-reset values).
  const now = Date.now();
  let analysesUsed = profile.analyses_this_month ?? 0;
  let resetAt =
    profile.month_reset_at ?? new Date(now + 30 * 24 * 60 * 60 * 1000).toISOString();

  if (new Date(resetAt).getTime() <= now) {
    // Advance one month from the past anchor. Use the existing reset
    // date as the base rather than now() so the billing cycle
    // anniversary stays consistent even if the user doesn't visit for
    // multiple months. (Pathological case: user gone for 90 days;
    // they get one reset back on their cycle, not three.)
    const nextReset = new Date(resetAt);
    while (nextReset.getTime() <= now) {
      nextReset.setMonth(nextReset.getMonth() + 1);
    }
    analysesUsed = 0;
    resetAt = nextReset.toISOString();
    await supabase
      .from('profiles')
      .update({
        analyses_this_month: 0,
        month_reset_at: resetAt,
      } as never)
      .eq('id', user.id);
  }

  const tier = resolveTier(profile.tier);
  const limits = TIER_LIMITS[tier];

  // Optional ?analysis_id= → also surface the chat_messages_count for
  // that specific analysis (used by the nav UsageChip + the chat
  // limit banner). Ownership-checked via RLS.
  let usedForAnalysis: number | undefined;
  const analysisId = request.nextUrl.searchParams.get('analysis_id');
  if (analysisId && UUID_RE.test(analysisId)) {
    const { data: row } = await supabase
      .from('analyses')
      .select('chat_messages_count, user_id')
      .eq('id', analysisId)
      .maybeSingle<
        Pick<AnalysesRow, 'chat_messages_count' | 'user_id'>
      >();
    if (row && row.user_id === user.id) {
      usedForAnalysis = row.chat_messages_count ?? 0;
    }
  }

  const snapshot: UsageSnapshot = {
    tier,
    analyses: {
      used: analysesUsed,
      limit: limits.analysesPerMonth,
      resetAt,
    },
    chat: {
      perAnalysisLimit: limits.chatMessagesPerAnalysis,
      ...(usedForAnalysis !== undefined ? { usedForAnalysis } : {}),
    },
  };
  return NextResponse.json(snapshot);
}
