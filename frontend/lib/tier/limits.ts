/**
 * Phase 5.6.0 — TRAX is now a single free tier showcase app.
 *
 * The Phase 5.4/5.5 monetization architecture (free/pro/studio with
 * different quotas, locked features, and Stripe stubs) was torn
 * down. This module survives as a permissive shim so existing
 * imports across API routes, page components, and the lock UI files
 * keep working without rewrites — every tier resolves to the same
 * unlimited / fully-unlocked state.
 *
 * Practical effect of the collapse:
 *   - analysesPerMonth and chatMessagesPerAnalysis are MAX_SAFE_INTEGER
 *     so every quota check (`used >= limit`) returns false.
 *   - auditAccess is 'full' so the audit paywall branch never fires.
 *   - chatContextLevel is 'full' so the Buddy chat backend always
 *     sends the rich session context to the LLM.
 *   - tellMeMoreUnlocked is true so the locked-button slot is never
 *     rendered.
 *
 * The lock + pricing components (BlurredLock, LockedButton,
 * LimitBanner, ContextualUpgradeModal, AuditPaywall, PricingShell
 * and friends) are kept on disk but no longer mounted by any page.
 * If TRAX ever monetises again, restoring tier-specific limits is a
 * one-file change here plus re-wiring the conditional renderers.
 */

export type SubscriptionTier = 'free' | 'pro' | 'studio';

/** Retained for component prop signatures that still type-narrow on
 *  audit access. With the 5.6.0 tear-down it's always 'full'. */
export type AuditAccess = 'none' | 'full';

/** Retained for chat-context call sites that still type-narrow. With
 *  the 5.6.0 tear-down it's always 'full'. */
export type ChatContextLevel = 'basic' | 'full';

export interface TierLimits {
  analysesPerMonth: number;
  chatMessagesPerAnalysis: number;
  tellMeMoreUnlocked: boolean;
  auditAccess: AuditAccess;
  chatContextLevel: ChatContextLevel;
  studioAdapterEarlyAccess: boolean;
  displayName: string;
  monthlyPriceUsd: number;
}

// Single permissive definition — every tier key returns the same
// unlimited state. The three keys persist so existing
// `TIER_LIMITS[tier]` indexing still type-checks; future cleanup can
// fold them into one if desired.
const UNLIMITED_TIER: TierLimits = {
  analysesPerMonth: Number.MAX_SAFE_INTEGER,
  chatMessagesPerAnalysis: Number.MAX_SAFE_INTEGER,
  tellMeMoreUnlocked: true,
  auditAccess: 'full',
  chatContextLevel: 'full',
  studioAdapterEarlyAccess: true,
  displayName: 'TRAX',
  monthlyPriceUsd: 0,
};

export const TIER_LIMITS: Record<SubscriptionTier, TierLimits> = {
  free:   UNLIMITED_TIER,
  pro:    UNLIMITED_TIER,
  studio: UNLIMITED_TIER,
};

/** Retained for callers that resolve a possibly-null profile tier. */
export function resolveTier(value: unknown): SubscriptionTier {
  if (value === 'pro' || value === 'studio') return value;
  return 'free';
}

/** Retained for legacy callers; with the tear-down nothing is
 *  gated, so any caller of this is on a code path that's no longer
 *  reached. */
export function tierThatUnlocks(
  _feature: 'tellMeMore' | 'fullAudit' | 'studioAdapter',
): SubscriptionTier {
  return 'free';
}

export interface UsageSnapshot {
  tier: SubscriptionTier;
  analyses: {
    used: number;
    limit: number;
    resetAt: string;        // ISO timestamp of next reset
  };
  chat: {
    perAnalysisLimit: number;
    /** Optional — populated when /api/user/usage is called with an
     *  ?analysis_id=<uuid> query param. */
    usedForAnalysis?: number;
  };
}

