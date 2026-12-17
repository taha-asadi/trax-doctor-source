/**
 * TRAX Doctor API contracts.
 *
 * These types mirror the actual FastAPI /analyze response shape (see
 * main.py:409 onward), NOT the speculative shape sketched in HANDOFF §9.
 * The brief's Q3 decision is to use the backend's real dimension names
 * (arrangement / harmony / groove / completion / complexity / mix) and
 * map to display labels at the UI layer.
 *
 * Two response shapes exist depending on `mode`:
 *   - mode='project' + analysis_source='als'   → full project analysis
 *   - mode='project' + analysis_source='audio' → audio-as-project (Phase 2A.3)
 *   - mode='master' | 'mixdown'                → legacy audio-only (rarely
 *     used post-Phase 2A.3; kept for completeness).
 *
 * Phase 3 stores the whole JSON in analyses.raw_response and surfaces
 * only AnalysisHeader fields + a raw debug dump on /analyses/[id].
 * Phase 4 wires the rest of these types into the rich dashboard.
 */

// ── Dimension display labels ────────────────────────────────────────────

export const DIMENSION_KEYS = [
  'arrangement',
  'harmony',
  'groove',
  'completion',
  'complexity',
  'mix',
] as const;

export type DimensionKey = (typeof DIMENSION_KEYS)[number];

export const DIMENSION_LABELS: Record<DimensionKey, string> = {
  arrangement: 'Arrangement',
  harmony: 'Harmony',
  groove: 'Groove',
  completion: 'Completion',
  complexity: 'Complexity',
  mix: 'Mix',
};

// ── FastAPI /analyze response ───────────────────────────────────────────

export type AnalysisSource = 'als' | 'audio';

export interface ProjectStats {
  bpm: number | null;
  key: string | null;
  time_signature: string;
  arrangement_bars: number;
  total_tracks: number | null;
  total_clips: number | null;
  midi_notes: number | null;
  ableton_version: string | null;
}

export interface ProjectScores {
  arrangement: number;
  harmony: number;
  groove: number;
  completion: number;
  /** Numeric value (0-100) — used for the radar plot. */
  complexity: number;
  /** Categorical complexity bucket — used for the badge UI. */
  complexity_state: 'below' | 'at' | 'above';
  complexity_numeric: number;
  mix: number;
  has_master_limiter?: boolean;
  total: number;
}

export interface ProjectHeadline {
  verdict: string;
  score_now: number | null;
  score_projected: number | null;
  headline_actions: string[];
  remaining_minutes: number;
}

/**
 * Roadmap action from the LLM diagnosis pass. Real shape from the
 * backend's ``_extract_analysis`` — what Claude is asked to emit per
 * the analyzer prompt. Most fields are required in practice but a
 * couple stay optional because Claude sometimes omits them on
 * lower-impact actions.
 */
export type RoadmapImpact = 'critical' | 'high' | 'medium' | 'low';
export type RoadmapCategory = 'mix' | 'musical' | 'arrangement' | 'sound_design';
export type RoadmapTimeEstimate =
  | '15 minutes'
  | '30 minutes'
  | '1 hour'
  | '2 hours'
  | 'half day';
export type RoadmapConfidence = 'high' | 'worth_checking';

export interface RoadmapAsset {
  type: string;
  params?: Record<string, unknown>;
}

export interface RoadmapAction {
  priority: number;
  impact: RoadmapImpact;
  time_estimate: RoadmapTimeEstimate;
  category: RoadmapCategory;
  title: string;
  why: string;
  how: string;
  tracks_affected?: string[];
  before_after?: string;
  confidence?: RoadmapConfidence;
  projected_score_delta?: number;
  generatable_assets?: RoadmapAsset[];
}

export interface GenreInfo {
  detected: string;
  subgenre: string;
  subgenre_description: string;
  benchmark_source: string;
  ambiguous: boolean;
  low_confidence: boolean;
  top: { genre: string; confidence_pct: number; signals: string[] }[];
}

/** Legacy free-text strengths/opportunities envelope — kept around for
 *  callers that still pull from it. The new dashboard uses the
 *  Comparison.standout_strengths / style_signatures / growth_opportunities
 *  arrays of strings emitted by ReferenceComparison. */
export interface SignatureTrait {
  type: 'strength' | 'signature' | 'opportunity';
  headline: string;
  detail: string;
}

/**
 * LLM-emitted structured strength in the action_plan envelope. Distinct
 * from `comparison.standout_strengths` (those are flat strings from KB
 * percentile placement). The Tasadi Brain ships title + detail prose +
 * the actual track names from the user's session that exemplify the
 * strength — the evidence_tracks chips are a deliberate "the doctor
 * saw your work" trust signal.
 */
export interface DiagnosisStrength {
  title: string;
  detail: string;
  evidence_tracks?: string[];
}

// ── Comparison (Phase 2A.2 ReferenceComparison.to_dict()) ───────────────

export type ComparisonPosition =
  | 'within_range'
  | 'below_range'
  | 'above_range'
  | 'extreme_low'
  | 'extreme_high';

export type ComparisonPatternFamily =
  | 'harmonic'
  | 'rhythmic'
  | 'structural'
  | 'melodic'
  | 'voice_leading'
  | 'production';

export interface ComparisonDimension {
  dimension_key: string;
  dimension_name: string;
  icon?: string;
  user_value: unknown;
  genre_norm_p25: number;
  genre_norm_p50: number;
  genre_norm_p75: number;
  user_percentile: number;
  position: ComparisonPosition;
  insight: string;
  actionable_suggestion: string | null;
  is_style_signature: boolean;
  pattern_family: ComparisonPatternFamily;
}

export interface ComparisonData {
  overall_genre_fit: number;
  detected_genre: string;
  dimensions: ComparisonDimension[];
  standout_strengths: string[];
  growth_opportunities: string[];
  style_signatures: string[];
  kb_low_sample: boolean;
  skipped_dimensions: string[];
  /** Legacy alias — the genre_fit column also persists overall_genre_fit. */
  genre_fit_pct?: number;
  /** Some callers (older code) read from signature_traits. */
  signature_traits?: SignatureTrait[];
}

// ── Mix Report (Phase 2B MixAnalysis.to_dict()) ─────────────────────────

export interface MixFrequencyBalance {
  bass_balance: string;
  low_mid_balance: string;
  mid_balance: string;
  high_mid_balance: string;
  treble_balance: string;
  overall_tilt: 'balanced' | 'dark' | 'bright';
  target_curve_match: number;
  band_deltas_db: Record<string, number>;
  insights: string[];
  suggestions: string[];
}

export interface MixDynamics {
  crest_factor: number;
  loudness_range_lu: number;
  is_over_compressed: boolean;
  is_under_compressed: boolean;
  drum_punch_score: number;
  sustained_vs_transient_ratio: number;
  insights: string[];
  suggestions: string[];
}

export interface MixStereoField {
  width_at_low: number;
  width_at_mid: number;
  width_at_high: number;
  is_bass_too_wide: boolean;
  is_high_too_narrow: boolean;
  mono_compatibility: number;
  side_to_mid_ratio: number;
  phase_correlation: number;
  insights: string[];
  suggestions: string[];
}

export interface MixHeadroom {
  peak_db: number;
  rms_db: number;
  headroom_db: number;
  clipping_detected: boolean;
  intersample_peaks_detected: boolean;
  is_ready_for_mastering: boolean;
  suggested_pre_master_gain: number;
  insights: string[];
  suggestions: string[];
}

export interface MixMaskingIssue {
  masked_element: string;
  masking_element: string;
  frequency_range_hz: [number, number];
  severity: 'minor' | 'moderate' | 'severe';
  suggestion: string;
}

export interface MixActionableItem {
  category: 'frequency' | 'dynamics' | 'stereo' | 'headroom' | 'masking';
  severity: 'minor' | 'moderate' | 'critical';
  issue: string;
  suggestion: string;
  target_value: string | null;
  affected_frequency_range: [number, number] | null;
}

export interface MixReport {
  overall_mix_quality: number;
  genre: string;
  frequency_balance: MixFrequencyBalance;
  dynamic_range: MixDynamics;
  stereo_field: MixStereoField;
  headroom: MixHeadroom;
  masking_issues: MixMaskingIssue[];
  actionable_items: MixActionableItem[];
  genre_match_score: number;
  has_audio_samples: boolean;
}

// ── Master Report (Phase 2C MasteringAnalysis.to_dict()) ────────────────

export interface MasterPlatformResult {
  platform: string;
  is_compatible: boolean;
  target_lufs: number;
  current_lufs: number;
  delta_lu: number;
  will_be_normalized: boolean;
  will_lose_dynamics: boolean;
  recommendation: string;
}

export interface MasterStreamingCompatibility {
  spotify_compatible: MasterPlatformResult;
  apple_music_compatible: MasterPlatformResult;
  youtube_compatible: MasterPlatformResult;
  tidal_compatible: MasterPlatformResult;
  soundcloud_compatible: MasterPlatformResult;
  overall_best_fit: string;
  insights: string[];
  suggestions: string[];
}

export interface MasterTonalBalance {
  reference_curve: string;
  delta_from_pop_master: Record<string, number>;
  delta_from_electronic_master: Record<string, number>;
  delta_from_acoustic_master: Record<string, number>;
  delta_from_hip_hop_master: Record<string, number>;
  delta_from_genre_typical: Record<string, number>;
  is_translation_friendly: boolean;
  estimated_translation_score: number;
  insights: string[];
  suggestions: string[];
}

export interface MasterCharacter {
  perceived_loudness: number;
  dynamic_density: number;
  transient_preservation: number;
  bass_extension: number;
  high_air: number;
  estimated_genre_match: number;
  descriptive_character: string;
  insights: string[];
  suggestions: string[];
}

export interface MasterDeliveryRequirements {
  sample_rate_ok: boolean;
  sample_rate: number;
  bit_depth_ok: boolean | null;
  bit_depth: number | null;
  file_format_appropriate: boolean;
  file_format: string;
  embedded_metadata_present: boolean;
  isrc_present: boolean;
  suggestions: string[];
  notes: string[];
}

export interface MasterChecklistItem {
  category: 'levels' | 'tonal' | 'dynamics' | 'stereo' | 'technical';
  status: 'ready' | 'warning' | 'critical';
  requirement: string;
  current_state: string;
  action_needed: string | null;
}

export interface MasterActionableItem {
  category:
    | 'levels'
    | 'tonal'
    | 'character'
    | 'streaming'
    | 'delivery'
    | 'dynamics'
    | 'stereo'
    | 'technical';
  severity: 'minor' | 'moderate' | 'critical';
  issue: string;
  suggestion: string;
  target_value: string | null;
}

export interface MasterReport {
  overall_master_readiness: number;
  genre: string;
  streaming_compatibility: MasterStreamingCompatibility;
  tonal_balance: MasterTonalBalance;
  master_character: MasterCharacter;
  delivery_requirements: MasterDeliveryRequirements;
  pre_master_checklist: MasterChecklistItem[];
  actionable_items: MasterActionableItem[];
}

/** The full /analyze response for the project pipeline (ALS + audio). */
export interface AnalyzeProjectResponse {
  mode: 'project';
  filename: string;
  headline: ProjectHeadline;
  strengths: string[];
  stats: ProjectStats;
  tracks: unknown[];
  scores: ProjectScores | null;
  diagnosis: string;
  action_plan: RoadmapAction[];
  genre: GenreInfo;
  mix_readiness: unknown | null;
  dj_readiness: unknown | null;
  emotional_arc: Record<string, unknown>;
  tension_map: Record<string, unknown>;
  hook_assessments: Record<string, unknown>;
  harmonic_journey: Record<string, unknown>;
  comparison: ComparisonData | null;
  analysis_source: AnalysisSource;
  mix_report: MixReport | null;
  mastering_report: MasterReport | null;
  /** Audio-source extras (Phase 2A.3) — null when analysis_source='als'. */
  audio_specific?: Record<string, unknown> | null;
  audio_metadata?: Record<string, unknown> | null;
  audio_raw?: Record<string, unknown> | null;
}

/** Legacy audio-only path response (mode='master' | 'mixdown'). */
export interface AnalyzeAudioOnlyResponse {
  mode: 'master' | 'mixdown';
  auto_detected: boolean;
  filename: string;
  profile: Record<string, unknown>;
  diagnosis: unknown;
  master_scores?: { loudness: number; tonal: number; dynamics: number; stereo: number };
  headline: { verdict: string; current_score: number | null };
  strengths: string[];
}

export type AnalyzeResponse = AnalyzeProjectResponse | AnalyzeAudioOnlyResponse;

// ── Next.js BFF contracts (route handlers) ──────────────────────────────

/** POST /api/analyses request body. */
export interface CreateAnalysisRequest {
  /** Storage path inside the 'uploads' bucket — `{user_id}/{...}`. */
  storage_path: string;
  file_name: string;
  file_type: string;
  file_size_bytes: number;
}

/** POST /api/analyses success response. */
export interface CreateAnalysisResponse {
  id: string;
  status: 'processing' | 'complete' | 'failed';
  redirect_to: string;
}

/**
 * GET /api/analyses/[id] response — mirrors the analyses row shape with
 * camelCase keys. JSONB columns are unboxed to their typed shapes when
 * status='complete'.
 */
export interface AnalysisRecord {
  id: string;
  status: 'pending' | 'uploading' | 'processing' | 'complete' | 'failed';
  file_name: string;
  file_type: string;
  file_size_bytes: number;
  track_name: string | null;
  bpm: number | null;
  key: string | null;
  duration_seconds: number | null;
  detected_genre: string | null;
  analysis_source: AnalysisSource | null;
  scores: ProjectScores | null;
  overall_score: number | null;
  roadmap: RoadmapAction[] | null;
  comparison: ComparisonData | null;
  mix_report: MixReport | null;
  master_report: MasterReport | null;
  signature_traits: SignatureTrait[] | null;
  failed_stage: string | null;
  error_code: string | null;
  error_message: string | null;
  created_at: string;
  completed_at: string | null;
}

/**
 * Categorised processing failure codes. Drives the error-state UI on
 * /processing/[id] — see errors-loading.html for the doctor variant
 * + copy each one maps to.
 */
export type AnalysisErrorCode =
  | 'file_too_large'
  | 'unsupported_format'
  | 'upload_failed'
  | 'parse_failed'
  | 'analysis_failed'
  | 'llm_timeout'
  | 'llm_error'
  | 'rate_limited'
  | 'unknown';

// ── SSE event shapes (from FastAPI /analyze-stream) ─────────────────────

/**
 * Status step identifiers. Match the `step` field emitted by the
 * backend's status events. The Next.js processing page maps these to
 * the visual progress stages.
 */
export type SseStatusStep =
  | 'parse'
  | 'score'
  | 'comparison'
  | 'ai'
  | 'roadmap'
  | 'mix'
  | 'master';

export interface SseStatusEvent {
  type: 'status';
  payload: { step: SseStatusStep; label: string };
}

export interface SseStatsEvent {
  type: 'stats';
  payload: {
    filename: string;
    stats: ProjectStats;
    scores: ProjectScores;
    genre: GenreInfo;
    tracks?: unknown[];
    mix_readiness?: unknown;
    dj_readiness?: unknown;
    emotional_arc?: Record<string, unknown>;
    tension_map?: Record<string, unknown>;
    hook_assessments?: Record<string, unknown>;
    harmonic_journey?: Record<string, unknown>;
  };
}

export interface SseAudioReadyEvent {
  type: 'audio_ready';
  payload: {
    filename: string;
    analysis_source: 'audio';
    headline: ProjectHeadline;
    stats: ProjectStats;
    scores: null;
    genre: GenreInfo;
    audio_specific?: Record<string, unknown>;
    audio_metadata?: Record<string, unknown>;
    audio_raw?: Record<string, unknown>;
  };
}

export interface SseDiagnosisChunkEvent {
  type: 'diagnosis_chunk';
  payload: { chunk: string };
}

export interface SseActionPlanEvent {
  type: 'action_plan';
  payload: {
    diagnosis: string;
    action_plan: RoadmapAction[];
    /** Structured objects, not strings — earlier loose `string[]` caused
     *  "objects are not valid as a React child" in DoctorsNotesCard. */
    strengths: DiagnosisStrength[];
    headline: ProjectHeadline;
  };
}

export interface SseComparisonEvent {
  type: 'comparison';
  payload: ComparisonData;
}

export interface SseMixReportEvent {
  type: 'mix_report';
  payload: MixReport;
}

export interface SseMasterReportEvent {
  type: 'master_report';
  payload: MasterReport;
}

export interface SseDoneEvent {
  type: 'done';
  payload: {
    mode: string;
    analysis_source?: AnalysisSource;
    filename: string;
  };
}

export interface SseErrorEvent {
  type: 'error';
  payload: { detail: string };
}

/** Discriminated union of every SSE event the streaming pipeline emits. */
export type SseEvent =
  | SseStatusEvent
  | SseStatsEvent
  | SseAudioReadyEvent
  | SseDiagnosisChunkEvent
  | SseActionPlanEvent
  | SseComparisonEvent
  | SseMixReportEvent
  | SseMasterReportEvent
  | SseDoneEvent
  | SseErrorEvent;

/** Translate raw FastAPI HTTP status + detail to our error code. */
export function classifyFastApiError(status: number): AnalysisErrorCode {
  if (status === 413) return 'file_too_large';
  if (status === 400) return 'unsupported_format';
  if (status === 422) return 'parse_failed';
  if (status === 429) return 'rate_limited';
  if (status === 504) return 'llm_timeout';
  if (status === 502) return 'llm_error';
  if (status >= 500) return 'analysis_failed';
  return 'unknown';
}
