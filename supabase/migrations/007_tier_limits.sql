-- ============================================================
-- TRAX Doctor — Phase 5.5: tier-limit infrastructure.
--
-- profiles already carries:
--   tier                 text  CHECK (tier IN ('free', 'pro'))
--   analyses_this_month  integer DEFAULT 0
--   month_reset_at       timestamptz DEFAULT month-anchor
--
-- This migration extends those to the three-tier model + adds a
-- per-analysis chat counter so the chat endpoint can enforce the
-- 10/30/50 message-per-analysis caps:
--
--   1. Extend profiles.tier CHECK to include 'studio'.
--   2. Add analyses.chat_messages_count (integer, default 0).
--   3. Re-grant service_role on the affected tables (idempotent;
--      same defensive pattern from migrations 004/005/006).
-- ============================================================

-- 1. Extend the tier CHECK to include 'studio'. Drop the implicit
--    auto-generated constraint name + re-add with the full set.
ALTER TABLE public.profiles
  DROP CONSTRAINT IF EXISTS profiles_tier_check;

ALTER TABLE public.profiles
  ADD CONSTRAINT profiles_tier_check
  CHECK (tier IN ('free', 'pro', 'studio'));

-- 2. Per-analysis chat counter. Free tier caps at 10 messages per
--    analysis; Pro at 30; Studio at 50. The chat proxy increments
--    on each user→assistant turn pair and blocks new sends when the
--    count meets the limit.
ALTER TABLE public.analyses
  ADD COLUMN IF NOT EXISTS chat_messages_count INTEGER NOT NULL DEFAULT 0;

COMMENT ON COLUMN public.analyses.chat_messages_count IS
  'Phase 5.5: count of completed chat turns (user msg + assistant reply = 1) on this analysis. Drives the per-analysis chat message cap by subscription tier.';

-- 3. Defensive grants — auto-grant event trigger doesn't fire for
--    raw SQL migrations, so re-asserting service_role + authenticated
--    access on the affected tables. Already covered by 004 / 005 but
--    re-running these statements is a no-op when grants exist.
GRANT SELECT, INSERT, UPDATE, DELETE ON public.analyses TO service_role;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.analyses TO authenticated;
GRANT SELECT, INSERT, UPDATE         ON public.profiles TO service_role;
GRANT SELECT, INSERT, UPDATE         ON public.profiles TO authenticated;
