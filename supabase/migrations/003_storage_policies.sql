-- ============================================================
-- TRAX Doctor — Storage bucket setup + policies.
-- Run AFTER 002_rls_policies.sql.
--
-- Buckets:
--   'uploads'     — user-uploaded .als / audio files (private)
--   'midi-assets' — generated MIDI files (Pro-only download)
-- ============================================================

-- Bucket creation. Idempotent.
INSERT INTO storage.buckets (id, name, public)
VALUES ('uploads', 'uploads', false)
ON CONFLICT (id) DO NOTHING;

INSERT INTO storage.buckets (id, name, public)
VALUES ('midi-assets', 'midi-assets', false)
ON CONFLICT (id) DO NOTHING;

-- ────────────────────────────────────────────────────────────
-- 'uploads' bucket — folder-per-user, owner-only access
-- ────────────────────────────────────────────────────────────

CREATE POLICY "uploads_owner_insert"
  ON storage.objects FOR INSERT
  TO authenticated
  WITH CHECK (
    bucket_id = 'uploads'
    AND (storage.foldername(name))[1] = auth.uid()::text
  );

CREATE POLICY "uploads_owner_select"
  ON storage.objects FOR SELECT
  TO authenticated
  USING (
    bucket_id = 'uploads'
    AND (storage.foldername(name))[1] = auth.uid()::text
  );

CREATE POLICY "uploads_owner_delete"
  ON storage.objects FOR DELETE
  TO authenticated
  USING (
    bucket_id = 'uploads'
    AND (storage.foldername(name))[1] = auth.uid()::text
  );

-- ────────────────────────────────────────────────────────────
-- 'midi-assets' bucket — Pro-only download, folder-per-user
-- ────────────────────────────────────────────────────────────

CREATE POLICY "midi_pro_select"
  ON storage.objects FOR SELECT
  TO authenticated
  USING (
    bucket_id = 'midi-assets'
    AND (storage.foldername(name))[1] = auth.uid()::text
    AND (SELECT tier FROM public.profiles WHERE id = auth.uid()) = 'pro'
  );

-- MIDI inserts happen via the API layer with service-role auth.
