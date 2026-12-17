/**
 * Supabase database types.
 *
 * Phase 0 ships a hand-written stub matching the schema in
 * supabase/migrations/001_initial_schema.sql. In Phase 2, after the project
 * is provisioned, regenerate this file via:
 *
 *     npx supabase gen types typescript --project-id <PROJECT_REF> > lib/supabase/types.ts
 *
 * For now the stub keeps strict TS happy and documents the table shapes
 * we'll consume.
 */

export type Tier = 'free' | 'pro';

export type SubscriptionStatus =
  | 'inactive'
  | 'trialing'
  | 'active'
  | 'past_due'
  | 'paused'
  | 'canceled';

export type AnalysisStatus = 'pending' | 'uploading' | 'processing' | 'complete' | 'failed';

export type AssetType = 'chord' | 'bass' | 'melody_direction';

export interface ProfilesRow {
  id: string;
  email: string;
  full_name: string | null;
  avatar_url: string | null;
  tier: Tier;
  stripe_customer_id: string | null;
  stripe_subscription_id: string | null;
  subscription_status: SubscriptionStatus;
  trial_ends_at: string | null;
  current_period_end: string | null;
  analyses_this_month: number;
  month_reset_at: string;
  email_notifications: boolean;
  product_updates: boolean;
  beta_features: boolean;
  public_shares_enabled: boolean;
  created_at: string;
  updated_at: string;
}

export interface AnalysesRow {
  id: string;
  user_id: string;
  file_name: string;
  file_type: string;
  file_size_bytes: number;
  storage_path: string;
  file_url: string | null;
  track_name: string | null;
  bpm: number | null;
  key: string | null;
  duration_seconds: number | null;
  detected_genre: string | null;
  status: AnalysisStatus;
  failed_stage: string | null;
  error_message: string | null;
  error_code: string | null;
  scores: Record<string, unknown> | null;
  overall_score: number | null;
  genre_fit_pct: number | null;
  section_count: number | null;
  roadmap: Record<string, unknown>[] | null;
  comparison: Record<string, unknown> | null;
  mix_report: Record<string, unknown> | null;
  master_report: Record<string, unknown> | null;
  signature_traits: Record<string, unknown>[] | null;
  is_public: boolean;
  public_share_id: string | null;
  shared_at: string | null;
  view_count: number;
  created_at: string;
  completed_at: string | null;
  updated_at: string;
  // Phase 5.6 Buddy fields (migration 005).
  verdict: string | null;
  tell_me_more: Record<string, unknown> | null;
  chat_history: Record<string, unknown>[];
  // Phase 5.5 — per-analysis chat message counter (migration 007).
  // Drives the per-analysis chat cap by subscription tier.
  chat_messages_count: number;
}

export interface AssetsRow {
  id: string;
  analysis_id: string;
  type: AssetType;
  variation_index: number;
  variation_name: string;
  variation_meta: string | null;
  storage_path: string | null;
  notes: Record<string, unknown>[] | null;
  direction_data: Record<string, unknown> | null;
  download_count: number;
  created_at: string;
}

export interface Database {
  public: {
    Tables: {
      profiles: {
        Row: ProfilesRow;
        Insert: Partial<ProfilesRow> & Pick<ProfilesRow, 'id' | 'email'>;
        Update: Partial<ProfilesRow>;
      };
      analyses: {
        Row: AnalysesRow;
        Insert: Partial<AnalysesRow> &
          Pick<
            AnalysesRow,
            'user_id' | 'file_name' | 'file_type' | 'file_size_bytes' | 'storage_path'
          >;
        Update: Partial<AnalysesRow>;
      };
      assets: {
        Row: AssetsRow;
        Insert: Partial<AssetsRow> &
          Pick<AssetsRow, 'analysis_id' | 'type' | 'variation_index' | 'variation_name'>;
        Update: Partial<AssetsRow>;
      };
    };
    Views: {
      shared_analyses: {
        Row: Pick<
          AnalysesRow,
          | 'id'
          | 'public_share_id'
          | 'track_name'
          | 'bpm'
          | 'key'
          | 'duration_seconds'
          | 'detected_genre'
          | 'overall_score'
          | 'genre_fit_pct'
          | 'section_count'
          | 'signature_traits'
          | 'shared_at'
          | 'view_count'
        >;
      };
    };
  };
}
