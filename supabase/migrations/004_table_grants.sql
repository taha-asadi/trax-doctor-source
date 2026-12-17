-- ============================================================
-- TRAX Doctor — Explicit table grants for the authenticated role.
--
-- Symptom this fixes: "permission denied for table profiles" raised
--   by the analyses INSERT policy's WITH CHECK subquery
--     (SELECT tier FROM public.profiles WHERE id = auth.uid())
--   even though the user owns the row and the profiles_self_select
--   RLS policy permits the read.
--
-- Root cause: Supabase normally grants ALL on public.* to anon /
--   authenticated / service_role via an event trigger fired when
--   tables are created through the dashboard / realtime pipeline.
--   Tables created exclusively via raw SQL migrations (as we did in
--   001/002/003) can land without those grants in some projects —
--   RLS policies still attach, but the base table privilege is
--   missing so the subquery throws permission_denied before RLS
--   even gets a chance to filter.
--
-- The grants below are idempotent and additive — running them on a
-- project that already has them is a no-op. RLS policies remain the
-- canonical access control; these grants just unblock the base
-- privilege check that runs BEFORE RLS.
-- ============================================================

-- ────────────────────────────────────────────────────────────
-- profiles — authenticated may read/write their own row.
--   RLS (profiles_self_select / profiles_self_update from 002)
--   restricts WHICH rows.
-- ────────────────────────────────────────────────────────────
GRANT SELECT, INSERT, UPDATE ON public.profiles TO authenticated;

-- The handle_new_user trigger runs SECURITY DEFINER, but explicit
-- grant for the trigger's invoker keeps things tidy.
GRANT INSERT ON public.profiles TO authenticated;

-- ────────────────────────────────────────────────────────────
-- analyses — authenticated may CRUD their own rows.
-- ────────────────────────────────────────────────────────────
GRANT SELECT, INSERT, UPDATE, DELETE ON public.analyses TO authenticated;

-- ────────────────────────────────────────────────────────────
-- assets — authenticated may SELECT (Pro download), INSERT (server
--   action via service_role typically, but explicit grant helps when
--   the user-scoped client also needs read access).
-- ────────────────────────────────────────────────────────────
GRANT SELECT, INSERT ON public.assets TO authenticated;

-- ────────────────────────────────────────────────────────────
-- anon should remain restricted to the shared_analyses view (granted
-- separately in 001). No direct access to base tables.
-- ────────────────────────────────────────────────────────────
-- (Intentionally no anon grants here.)
