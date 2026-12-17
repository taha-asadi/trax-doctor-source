-- ============================================================
-- TRAX Doctor — Phase 5.6: Buddy LLM fields on analyses.
--
-- Three new columns persist the conversational TRAX outputs:
--
--   verdict        — single sentence "THE BIG THING" verdict.
--                    Generated server-side once per analysis after
--                    diagnosis completes; cached so re-renders /
--                    hard-refreshes don't trigger another LLM call.
--
--   tell_me_more   — { big_thing, quick_win, honest_take } trio.
--                    Generated on-demand the first time a producer
--                    clicks "Tell me more" (Pro tier feature, locked
--                    for free in Phase 5.5). Cached so subsequent
--                    visits show the same expansion.
--
--   chat_history   — array of {role, content, created_at} turns from
--                    the Buddy chat thread for this analysis. Frontend
--                    can pull the whole thread for context on
--                    reload. Default '[]' so .length works without a
--                    coalesce.
--
-- All three are nullable / empty by default. Existing rows continue
-- to work — Phase 5.2 frontend treats absent values as "not yet
-- generated" and shows the ACTIVE state.
-- ============================================================

ALTER TABLE public.analyses
  ADD COLUMN IF NOT EXISTS verdict      TEXT,
  ADD COLUMN IF NOT EXISTS tell_me_more JSONB,
  ADD COLUMN IF NOT EXISTS chat_history JSONB NOT NULL DEFAULT '[]'::jsonb;

-- Sanity: chat_history must be a JSON array (never an object / scalar).
ALTER TABLE public.analyses
  ADD CONSTRAINT analyses_chat_history_is_array
  CHECK (jsonb_typeof(chat_history) = 'array')
  NOT VALID;

-- Validate after add so existing rows (which have default '[]') pass.
ALTER TABLE public.analyses VALIDATE CONSTRAINT analyses_chat_history_is_array;

COMMENT ON COLUMN public.analyses.verdict      IS 'Phase 5.6: one-sentence "THE BIG THING" verdict from Buddy LLM. Cached after first generation.';
COMMENT ON COLUMN public.analyses.tell_me_more IS 'Phase 5.6: { big_thing, quick_win, honest_take } expansion. Cached after first generation.';
COMMENT ON COLUMN public.analyses.chat_history IS 'Phase 5.6: array of Buddy chat turns. Each entry: { role, content, created_at }.';

-- ────────────────────────────────────────────────────────────
-- Same class of grant-missing bug that bit `authenticated` in
-- migration 004 also affects `service_role` on the analyses table:
-- raw-SQL-created tables can land without Supabase's auto-grant
-- event trigger firing. Without these explicit grants, server-side
-- code using SUPABASE_SERVICE_ROLE_KEY hits
--   "permission denied for table analyses" (PostgREST code 42501)
-- before RLS gets a chance to evaluate.
--
-- service_role is meant to bypass RLS entirely; these grants give it
-- the base table privilege that lets that happen.
-- ────────────────────────────────────────────────────────────
GRANT SELECT, INSERT, UPDATE, DELETE ON public.analyses TO service_role;
GRANT SELECT, INSERT, UPDATE         ON public.profiles TO service_role;
GRANT SELECT, INSERT                 ON public.assets   TO service_role;
