-- ============================================================
-- TRAX Doctor — Phase 5.2: Studio waitlist.
--
-- Captures emails from the "Adapt to a template" CTA (Studio tier
-- — not yet built, the modal lets producers register interest).
-- Plain-vanilla table:
--
--   id          uuid primary key (random)
--   email       text (the captured address; case-folded on insert)
--   source      text (e.g. 'studio_modal'). Free-form tag so we can
--               attribute later signups from different surfaces.
--   user_id     uuid (nullable; populated when the producer is signed in)
--   analysis_id uuid (nullable; populated when the modal was opened
--               from a specific analysis page — useful context for
--               outreach).
--   created_at  timestamptz (default now())
--
-- We deliberately don't enforce uniqueness on email — a producer
-- might sign up multiple times from different surfaces, and we'd
-- rather see that signal than block it.
-- ============================================================

CREATE TABLE IF NOT EXISTS public.waitlist (
  id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  email       TEXT NOT NULL,
  source      TEXT,
  user_id     UUID REFERENCES auth.users(id) ON DELETE SET NULL,
  analysis_id UUID REFERENCES public.analyses(id) ON DELETE SET NULL,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  CONSTRAINT waitlist_email_format CHECK (email ~* '^[^@\s]+@[^@\s]+\.[^@\s]+$')
);

CREATE INDEX IF NOT EXISTS waitlist_email_idx       ON public.waitlist (email);
CREATE INDEX IF NOT EXISTS waitlist_user_id_idx     ON public.waitlist (user_id) WHERE user_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS waitlist_created_at_idx  ON public.waitlist (created_at DESC);

-- RLS — anyone can INSERT (anon and signed-in producers both sign up).
-- Only service_role reads (admin-only access to the list).
ALTER TABLE public.waitlist ENABLE ROW LEVEL SECURITY;

-- Anyone can add themselves.
CREATE POLICY waitlist_anyone_insert ON public.waitlist
  FOR INSERT WITH CHECK (true);

-- Signed-in users can read their own signups (for the "you're on the
-- waitlist" UI). Anon cannot read anything.
CREATE POLICY waitlist_self_select ON public.waitlist
  FOR SELECT USING (user_id IS NOT NULL AND user_id = auth.uid());

-- Grants — same dance as migrations 004 and 005. Auto-grant trigger
-- doesn't fire for raw-SQL-created tables, so explicit grants are
-- required for both anon (inserts via the public API) and
-- authenticated (signed-in producers).
GRANT INSERT         ON public.waitlist TO anon;
GRANT INSERT, SELECT ON public.waitlist TO authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.waitlist TO service_role;

COMMENT ON TABLE public.waitlist IS 'Phase 5.2: Studio-tier waitlist signups. Source tag distinguishes surface (studio_modal, etc.).';
