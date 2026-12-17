'use client';

import { useAuth } from '@/components/providers/AuthProvider';

/**
 * Thin wrapper around the AuthProvider context. Returns the current
 * Supabase user (or null when unauthenticated), plus the loading flag
 * that distinguishes "definitely signed out" from "still figuring it
 * out on first mount."
 */
export function useUser() {
  const { user, loading } = useAuth();
  return { user, loading };
}
