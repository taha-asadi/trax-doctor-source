'use client';

import { useQuery } from '@tanstack/react-query';

import { useUser } from '@/hooks/useUser';
import { createClient } from '@/lib/supabase/client';
import type { SubscriptionStatus, Tier } from '@/lib/supabase/types';

interface ProfileSlice {
  tier: Tier;
  subscription_status: SubscriptionStatus;
  analyses_this_month: number;
}

const FREE_MONTHLY_QUOTA = 3;

export interface TierState {
  tier: Tier;
  /** True only if tier === 'pro' AND subscription is actively billing. */
  isPro: boolean;
  analysesThisMonth: number;
  /** Pro tier returns Infinity. Free tier returns max(0, 3 - usage). */
  quotaRemaining: number;
  /** True when the user voluntarily paused a Pro subscription. */
  isPaused: boolean;
  /** True until the first profile fetch resolves. */
  loading: boolean;
}

/**
 * Per HANDOFF §8 Tier Enforcement. Pulls the current user's tier slice
 * from the profiles table, cached via TanStack Query. Returns sane
 * unauthed defaults until the user logs in.
 *
 * Treat this as a client-side hint, NOT an authorization gate. The
 * canonical tier check lives in RLS + server actions; this hook just
 * lets the UI show/hide Pro affordances quickly.
 */
export function useTier(): TierState {
  const { user, loading: userLoading } = useUser();

  const { data, isLoading } = useQuery<ProfileSlice | null>({
    queryKey: ['profile-tier', user?.id ?? null],
    queryFn: async () => {
      if (!user) return null;
      const supabase = createClient();
      const { data, error } = await supabase
        .from('profiles')
        .select('tier, subscription_status, analyses_this_month')
        .eq('id', user.id)
        .single();
      if (error) throw error;
      return data;
    },
    enabled: !!user,
  });

  const tier = data?.tier ?? 'free';
  const status = data?.subscription_status ?? 'inactive';
  const analysesThisMonth = data?.analyses_this_month ?? 0;
  const isPro = tier === 'pro' && status === 'active';

  return {
    tier,
    isPro,
    analysesThisMonth,
    quotaRemaining: isPro ? Infinity : Math.max(0, FREE_MONTHLY_QUOTA - analysesThisMonth),
    isPaused: status === 'paused',
    loading: userLoading || (!!user && isLoading),
  };
}
