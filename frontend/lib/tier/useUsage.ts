'use client';

import { useCallback, useEffect, useState } from 'react';

import type { UsageSnapshot } from '@/lib/tier/limits';

interface UseUsageState {
  snapshot: UsageSnapshot | null;
  loading: boolean;
  error: string | null;
  refresh: () => Promise<void>;
}

/**
 * Client-side hook that fetches /api/user/usage on mount.
 *
 * @param analysisId Optional. When provided, the response includes
 *                   chat.usedForAnalysis for that specific row.
 *
 * @returns snapshot + loading state. `refresh()` re-fetches manually
 *          after an action that should change usage (e.g. an upload
 *          completing, a chat message landing). Callers can also
 *          treat the snapshot as a stale-while-revalidate cache — the
 *          underlying server endpoint is cheap, no debouncing needed.
 */
export function useUsage(analysisId?: string): UseUsageState {
  const [snapshot, setSnapshot] = useState<UsageSnapshot | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetcher = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const url = analysisId
        ? `/api/user/usage?analysis_id=${encodeURIComponent(analysisId)}`
        : '/api/user/usage';
      const res = await fetch(url, { credentials: 'same-origin' });
      if (!res.ok) {
        const body = (await res.json().catch(() => ({}))) as {
          error?: string;
          detail?: string;
        };
        throw new Error(body.detail ?? body.error ?? `Request failed (${res.status})`);
      }
      const data = (await res.json()) as UsageSnapshot;
      setSnapshot(data);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }, [analysisId]);

  useEffect(() => {
    void fetcher();
  }, [fetcher]);

  return { snapshot, loading, error, refresh: fetcher };
}
