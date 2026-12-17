-- ============================================================
-- TRAX Doctor — Row Level Security policies.
-- Run AFTER 001_initial_schema.sql.
-- ============================================================

ALTER TABLE public.profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.analyses ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.assets   ENABLE ROW LEVEL SECURITY;

-- ────────────────────────────────────────────────────────────
-- PROFILES
-- ────────────────────────────────────────────────────────────

CREATE POLICY "profiles_self_select"
  ON public.profiles FOR SELECT
  USING (auth.uid() = id);

CREATE POLICY "profiles_self_update"
  ON public.profiles FOR UPDATE
  USING (auth.uid() = id)
  WITH CHECK (auth.uid() = id);

-- Profile INSERT happens via on_auth_user_created trigger (SECURITY
-- DEFINER) — no explicit INSERT policy needed for end users.

-- ────────────────────────────────────────────────────────────
-- ANALYSES
-- ────────────────────────────────────────────────────────────

-- Owners see all their own analyses.
CREATE POLICY "analyses_owner_select"
  ON public.analyses FOR SELECT
  USING (auth.uid() = user_id);

-- Free-tier quota enforcement (3 non-failed analyses per month).
-- Mirrors the quota check we run in the Next.js Route Handler; this
-- is the safety net at the DB layer.
CREATE POLICY "analyses_insert_with_quota"
  ON public.analyses FOR INSERT
  WITH CHECK (
    auth.uid() = user_id
    AND (
      (SELECT tier FROM public.profiles WHERE id = auth.uid()) = 'pro'
      OR (SELECT analyses_this_month FROM public.profiles WHERE id = auth.uid()) < 3
    )
  );

CREATE POLICY "analyses_owner_update"
  ON public.analyses FOR UPDATE
  USING (auth.uid() = user_id);

CREATE POLICY "analyses_owner_delete"
  ON public.analyses FOR DELETE
  USING (auth.uid() = user_id);

-- Public share — anonymous viewers can SELECT only rows where is_public
-- = true. We further constrain exposed columns via the shared_analyses
-- view, so use that view for public reads rather than the table itself.
CREATE POLICY "analyses_public_share_select"
  ON public.analyses FOR SELECT
  USING (is_public = true);

-- ────────────────────────────────────────────────────────────
-- ASSETS
-- ────────────────────────────────────────────────────────────

CREATE POLICY "assets_owner_select"
  ON public.assets FOR SELECT
  USING (
    EXISTS (
      SELECT 1 FROM public.analyses
      WHERE analyses.id = assets.analysis_id
      AND analyses.user_id = auth.uid()
    )
  );

-- Asset INSERT happens via the API layer with a service-role key (no
-- direct user inserts) — no INSERT policy needed.
