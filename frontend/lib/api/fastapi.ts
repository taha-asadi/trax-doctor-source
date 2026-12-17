/**
 * Server-side client for the FastAPI backend.
 *
 * Only used from Route Handlers + Server Actions — never imported into
 * client components. Reads FASTAPI_URL + FASTAPI_INTERNAL_TOKEN from the
 * environment; the latter is sent as `X-API-Key` per main.py:68.
 *
 * The backend's /analyze endpoint accepts multipart/form-data with a
 * `file` field. We forward the file bytes we just pulled from Supabase
 * Storage — the backend never sees the storage URL.
 */

import {
  classifyFastApiError,
  type AnalyzeResponse,
  type AnalysisErrorCode,
} from './types';

// 4 minutes. Sized to absorb complex .als analyses: the deep pipeline
// fires 4-5 sequential Claude calls (diagnosis + per-section roadmap +
// comparison narrative), and a heavily-arranged Trance / Techno project
// realistically takes 80-120s to walk through. Don't drop this back down
// without checking timing on a Lange-grade reference — anything tighter
// truncates legitimate work and surfaces as a misleading "timeout"
// error on otherwise-healthy uploads. The audio path runs faster
// (~30-60s), but a single ceiling keeps the code simple; per-path
// budgets land if/when we ship streaming analysis.
const DEFAULT_TIMEOUT_MS = 240_000;

export interface AnalyzeOptions {
  /** Raw file bytes pulled from Supabase Storage. Use a Blob when in
   *  doubt — the route handler converts ArrayBuffer responses up-front. */
  file: Blob;
  /** Original filename — backend uses this for extension detection. */
  fileName: string;
  /** Optional mode hint forwarded to FastAPI. Default 'auto'. */
  mode?: 'auto' | 'master' | 'mixdown';
  /** Per-call timeout in ms. Default 90s (LLM diagnosis dominates). */
  timeoutMs?: number;
}

export interface AnalyzeOk {
  ok: true;
  result: AnalyzeResponse;
}

export interface AnalyzeErr {
  ok: false;
  code: AnalysisErrorCode;
  status: number;
  detail: string;
}

export type AnalyzeOutcome = AnalyzeOk | AnalyzeErr;

/** Wrap the call in a discriminated union so callers never throw. */
export async function runFastApiAnalyze(opts: AnalyzeOptions): Promise<AnalyzeOutcome> {
  const url = process.env.FASTAPI_URL;
  if (!url) {
    return {
      ok: false,
      code: 'unknown',
      status: 0,
      detail: 'FASTAPI_URL not set on the server.',
    };
  }

  const apiKey = process.env.FASTAPI_INTERNAL_TOKEN;
  const headers: Record<string, string> = {};
  if (apiKey) headers['X-API-Key'] = apiKey;

  // Build multipart body manually via FormData — Node 20 + Web Fetch
  // support this natively, no extra deps.
  const form = new FormData();
  form.append('file', opts.file, opts.fileName);
  form.append('mode', opts.mode ?? 'auto');

  // Manual AbortController for timeout — Web Fetch doesn't take a `timeout`.
  const controller = new AbortController();
  const timer = setTimeout(
    () => controller.abort(new Error('fastapi-timeout')),
    opts.timeoutMs ?? DEFAULT_TIMEOUT_MS,
  );

  let response: Response;
  try {
    response = await fetch(`${url.replace(/\/$/, '')}/analyze`, {
      method: 'POST',
      headers,
      body: form,
      signal: controller.signal,
    });
  } catch (e: unknown) {
    clearTimeout(timer);
    const message = e instanceof Error ? e.message : String(e);
    const isAbort = message.includes('fastapi-timeout') || message.includes('aborted');
    return {
      ok: false,
      code: isAbort ? 'llm_timeout' : 'analysis_failed',
      status: 0,
      detail: isAbort
        ? 'Backend analysis timed out after 90 seconds.'
        : `Network error contacting FastAPI: ${message}`,
    };
  }
  clearTimeout(timer);

  if (!response.ok) {
    let detail = `FastAPI returned ${response.status}`;
    try {
      const json = (await response.json()) as { detail?: string };
      if (json.detail) detail = json.detail;
    } catch {
      // Non-JSON response body — keep the generic detail.
    }
    return {
      ok: false,
      code: classifyFastApiError(response.status),
      status: response.status,
      detail,
    };
  }

  try {
    const json = (await response.json()) as AnalyzeResponse;
    return { ok: true, result: json };
  } catch (e: unknown) {
    const message = e instanceof Error ? e.message : String(e);
    return {
      ok: false,
      code: 'analysis_failed',
      status: response.status,
      detail: `FastAPI returned malformed JSON: ${message}`,
    };
  }
}
