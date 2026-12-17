-- ============================================================
-- TRAX Doctor — initial schema (Phase 0).
-- Run in order: 001 -> 002 -> 003.
-- ============================================================

-- ────────────────────────────────────────────────────────────
-- PROFILES (extends Supabase auth.users)
-- ────────────────────────────────────────────────────────────
CREATE TABLE public.profiles (
  id uuid PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
  email text UNIQUE NOT NULL,
  full_name text,
  avatar_url text,

  -- Subscription state
  tier text NOT NULL DEFAULT 'free' CHECK (tier IN ('free', 'pro')),
  stripe_customer_id text UNIQUE,
  stripe_subscription_id text UNIQUE,
  subscription_status text NOT NULL DEFAULT 'inactive'
    CHECK (subscription_status IN (
      'inactive', 'trialing', 'active', 'past_due', 'paused', 'canceled'
    )),
  trial_ends_at timestamptz,
  current_period_end timestamptz,

  -- Usage tracking (free-tier quota enforcement; counts non-failed
  -- analyses per calendar month, including pending + processing so
  -- parallel uploads don't bypass the cap).
  analyses_this_month integer NOT NULL DEFAULT 0,
  month_reset_at timestamptz NOT NULL DEFAULT (date_trunc('month', now()) + interval '1 month'),

  -- Preferences
  email_notifications boolean NOT NULL DEFAULT true,
  product_updates boolean NOT NULL DEFAULT false,
  beta_features boolean NOT NULL DEFAULT false,
  public_shares_enabled boolean NOT NULL DEFAULT true,

  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_profiles_stripe_customer ON public.profiles (stripe_customer_id);
CREATE INDEX idx_profiles_tier ON public.profiles (tier);

-- Auto-create a profiles row when a new auth user signs up.
CREATE OR REPLACE FUNCTION public.handle_new_user()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
BEGIN
  INSERT INTO public.profiles (id, email, full_name, avatar_url)
  VALUES (
    NEW.id,
    NEW.email,
    NEW.raw_user_meta_data ->> 'full_name',
    NEW.raw_user_meta_data ->> 'avatar_url'
  );
  RETURN NEW;
END;
$$;

CREATE TRIGGER on_auth_user_created
AFTER INSERT ON auth.users
FOR EACH ROW EXECUTE FUNCTION public.handle_new_user();

-- ────────────────────────────────────────────────────────────
-- ANALYSES
-- ────────────────────────────────────────────────────────────
CREATE TABLE public.analyses (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,

  -- File info
  file_name text NOT NULL,
  file_type text NOT NULL,
  file_size_bytes bigint NOT NULL,
  storage_path text NOT NULL,
  file_url text,

  -- Track metadata (detected from file)
  track_name text,
  bpm numeric(5,2),
  key text,
  duration_seconds integer,
  detected_genre text,

  -- Status
  status text NOT NULL DEFAULT 'pending'
    CHECK (status IN ('pending', 'uploading', 'processing', 'complete', 'failed')),
  failed_stage text,
  error_message text,
  error_code text,

  -- Results (jsonb blobs from FastAPI)
  scores jsonb,
  overall_score integer,
  genre_fit_pct integer,
  section_count integer,
  roadmap jsonb,
  comparison jsonb,
  mix_report jsonb,
  master_report jsonb,
  signature_traits jsonb,

  -- Sharing
  is_public boolean NOT NULL DEFAULT false,
  public_share_id text UNIQUE,
  shared_at timestamptz,
  view_count integer NOT NULL DEFAULT 0,

  -- Timestamps
  created_at timestamptz NOT NULL DEFAULT now(),
  completed_at timestamptz,
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_analyses_user_id ON public.analyses (user_id);
CREATE INDEX idx_analyses_user_created ON public.analyses (user_id, created_at DESC);
CREATE INDEX idx_analyses_public_share ON public.analyses (public_share_id) WHERE is_public = true;
CREATE INDEX idx_analyses_status ON public.analyses (status);

-- ────────────────────────────────────────────────────────────
-- ASSETS
-- ────────────────────────────────────────────────────────────
CREATE TABLE public.assets (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  analysis_id uuid NOT NULL REFERENCES public.analyses(id) ON DELETE CASCADE,

  type text NOT NULL CHECK (type IN ('chord', 'bass', 'melody_direction')),
  variation_index integer NOT NULL,
  variation_name text NOT NULL,
  variation_meta text,

  -- For MIDI assets
  storage_path text,
  notes jsonb,

  -- For melody direction (prose)
  direction_data jsonb,

  download_count integer NOT NULL DEFAULT 0,

  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_assets_analysis ON public.assets (analysis_id);
CREATE INDEX idx_assets_type ON public.assets (analysis_id, type);

-- ────────────────────────────────────────────────────────────
-- USAGE TRACKING TRIGGERS
-- ────────────────────────────────────────────────────────────

-- Increment the monthly counter whenever a new non-failed analysis is
-- created OR when an existing analysis transitions OUT of 'failed' into
-- any other status. We deliberately count pending + processing + complete
-- because parallel uploads from the same user must not bypass the quota.
CREATE OR REPLACE FUNCTION public.increment_analysis_count()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
BEGIN
  IF TG_OP = 'INSERT' AND NEW.status <> 'failed' THEN
    UPDATE public.profiles
      SET analyses_this_month = analyses_this_month + 1
      WHERE id = NEW.user_id;

  ELSIF TG_OP = 'UPDATE'
        AND OLD.status = 'failed'
        AND NEW.status <> 'failed' THEN
    UPDATE public.profiles
      SET analyses_this_month = analyses_this_month + 1
      WHERE id = NEW.user_id;

  ELSIF TG_OP = 'UPDATE'
        AND OLD.status <> 'failed'
        AND NEW.status = 'failed' THEN
    -- An analysis that previously counted now failed: decrement back so
    -- the user isn't penalized for our own infra failures.
    UPDATE public.profiles
      SET analyses_this_month = GREATEST(0, analyses_this_month - 1)
      WHERE id = NEW.user_id;
  END IF;
  RETURN NEW;
END;
$$;

CREATE TRIGGER trg_increment_analysis_count
AFTER INSERT OR UPDATE OF status ON public.analyses
FOR EACH ROW EXECUTE FUNCTION public.increment_analysis_count();

-- Monthly reset. Run on a cron schedule (e.g., daily via Supabase
-- pg_cron extension). For dev, call manually:
--   select public.reset_monthly_quotas();
CREATE OR REPLACE FUNCTION public.reset_monthly_quotas()
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
BEGIN
  UPDATE public.profiles
    SET analyses_this_month = 0,
        month_reset_at = date_trunc('month', now()) + interval '1 month'
    WHERE month_reset_at <= now();
END;
$$;

-- ────────────────────────────────────────────────────────────
-- PUBLIC SHARE VIEW
-- ────────────────────────────────────────────────────────────
-- Limits which columns are exposed to anonymous visitors on a share page.
-- Full report bodies (roadmap, mix_report, master_report) stay private.
CREATE VIEW public.shared_analyses AS
SELECT
  id,
  public_share_id,
  track_name,
  bpm,
  key,
  duration_seconds,
  detected_genre,
  overall_score,
  genre_fit_pct,
  section_count,
  signature_traits,
  shared_at,
  view_count
FROM public.analyses
WHERE is_public = true;

GRANT SELECT ON public.shared_analyses TO anon;

-- ────────────────────────────────────────────────────────────
-- updated_at maintenance (single shared trigger function)
-- ────────────────────────────────────────────────────────────
CREATE OR REPLACE FUNCTION public.touch_updated_at()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
  NEW.updated_at = now();
  RETURN NEW;
END;
$$;

CREATE TRIGGER trg_profiles_updated_at
BEFORE UPDATE ON public.profiles
FOR EACH ROW EXECUTE FUNCTION public.touch_updated_at();

CREATE TRIGGER trg_analyses_updated_at
BEFORE UPDATE ON public.analyses
FOR EACH ROW EXECUTE FUNCTION public.touch_updated_at();
