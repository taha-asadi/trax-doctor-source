'use client';

import { useRouter } from 'next/navigation';
import { useState } from 'react';

import { DropZone } from '@/components/upload/DropZone/DropZone';
import type {
  CreateAnalysisResponse,
  AnalysisErrorCode,
} from '@/lib/api/types';
import { createClient } from '@/lib/supabase/client';

import styles from './UploadFlow.module.css';

type Stage = 'idle' | 'uploading' | 'submitting' | 'redirecting' | 'error';

interface UploadError {
  code: AnalysisErrorCode | 'quota_exceeded';
  message: string;
}

const MAX_FILE_SIZE_BYTES = 100 * 1024 * 1024;
const ALLOWED_EXTENSIONS = new Set(['als', 'wav', 'mp3', 'flac', 'aif', 'aiff', 'm4a']);

interface UploadFlowProps {
  /** Pre-validated authenticated user id — used to scope the storage path. */
  userId: string;
}

/**
 * Client wrapper around DropZone that drives the full upload pipeline:
 *
 *   1. Validate file (extension + size) locally — cheap user feedback.
 *   2. Upload to Supabase Storage at `{userId}/{timestamp}_{name}`.
 *   3. POST /api/analyses with the storage path so the server can pull
 *      the bytes back down and forward to FastAPI.
 *   4. Navigate to /processing/[id] when the row exists.
 *
 * Errors surface inline. Quota-exceeded (402) routes to /limit.
 */
export function UploadFlow({ userId }: UploadFlowProps) {
  const router = useRouter();
  const [stage, setStage] = useState<Stage>('idle');
  const [error, setError] = useState<UploadError | null>(null);

  const handleFile = async (file: File) => {
    setError(null);

    // Local validation — bounce obvious problems before touching the network.
    const ext = file.name.toLowerCase().split('.').pop() ?? '';
    if (!ALLOWED_EXTENSIONS.has(ext)) {
      setStage('error');
      setError({
        code: 'unsupported_format',
        message: `${ext.toUpperCase() || 'That file'} isn't a supported format. Try .als, .wav, .mp3, .flac, .aif, or .m4a.`,
      });
      return;
    }
    if (file.size > MAX_FILE_SIZE_BYTES) {
      setStage('error');
      setError({
        code: 'file_too_large',
        message: `That file is ${formatBytes(file.size)}. The current cap is ${formatBytes(MAX_FILE_SIZE_BYTES)}.`,
      });
      return;
    }

    // Storage upload — RLS enforces folder-per-user, so the path MUST
    // start with the user's id.
    setStage('uploading');
    const supabase = createClient();
    const safeName = file.name.replace(/[^a-zA-Z0-9._-]/g, '_');
    const storagePath = `${userId}/${Date.now()}_${safeName}`;

    const { error: uploadError } = await supabase.storage
      .from('uploads')
      .upload(storagePath, file, {
        cacheControl: '3600',
        upsert: false,
        contentType: file.type || 'application/octet-stream',
      });

    if (uploadError) {
      setStage('error');
      setError({
        code: 'upload_failed',
        message: `Storage upload failed: ${uploadError.message}`,
      });
      return;
    }

    // Create the analyses row + kick off FastAPI proxy.
    setStage('submitting');
    let response: Response;
    try {
      response = await fetch('/api/analyses', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          storage_path: storagePath,
          file_name: file.name,
          file_type: ext,
          file_size_bytes: file.size,
        }),
      });
    } catch (e) {
      setStage('error');
      setError({
        code: 'upload_failed',
        message: e instanceof Error ? e.message : 'Network error contacting the server.',
      });
      return;
    }

    if (response.status === 402) {
      // Quota exceeded — server tells us where to go.
      const body = (await response.json().catch(() => ({}))) as { redirect_to?: string };
      router.push(body.redirect_to ?? '/limit');
      return;
    }

    if (!response.ok) {
      const body = (await response.json().catch(() => ({}))) as {
        error?: string;
        detail?: string;
      };
      setStage('error');
      setError({
        code: (body.error as AnalysisErrorCode) ?? 'unknown',
        message: body.detail ?? `Server returned ${response.status}.`,
      });
      return;
    }

    const json = (await response.json()) as CreateAnalysisResponse & {
      redirect_to?: string;
    };
    setStage('redirecting');
    // Phase 4: navigate straight to /analyses/[id] — that route now owns
    // the live streaming UI. /processing/[id] was retired.
    router.push(json.redirect_to ?? `/analyses/${json.id}`);
  };

  const busy = stage === 'uploading' || stage === 'submitting' || stage === 'redirecting';
  const statusText: Record<Stage, string | null> = {
    idle: null,
    uploading: 'Uploading file to secure storage…',
    submitting: 'Handing the doctor your track…',
    redirecting: 'Loading the consultation room…',
    error: null,
  };

  return (
    <div className={styles.wrap}>
      <DropZone
        variant="hero"
        onFile={handleFile}
        className={busy ? styles.dropZoneBusy : ''}
      />

      {busy ? (
        <div className={styles.status} role="status" aria-live="polite">
          <span className={styles.spinner} aria-hidden="true" />
          {statusText[stage]}
        </div>
      ) : null}

      {error ? (
        <div className={styles.error} role="alert">
          <span className={styles.errorBadge}>{errorLabel(error.code)}</span>
          <span>{error.message}</span>
          <button
            type="button"
            className={styles.dismiss}
            onClick={() => {
              setError(null);
              setStage('idle');
            }}
          >
            Try again
          </button>
        </div>
      ) : null}
    </div>
  );
}

function formatBytes(bytes: number): string {
  if (bytes >= 1024 * 1024 * 1024) return `${(bytes / 1024 / 1024 / 1024).toFixed(1)} GB`;
  if (bytes >= 1024 * 1024) return `${(bytes / 1024 / 1024).toFixed(0)} MB`;
  if (bytes >= 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${bytes} B`;
}

function errorLabel(code: AnalysisErrorCode | 'quota_exceeded'): string {
  switch (code) {
    case 'file_too_large':
      return 'File too large';
    case 'unsupported_format':
      return 'Unsupported format';
    case 'upload_failed':
      return 'Upload failed';
    case 'parse_failed':
      return 'Parse failed';
    case 'analysis_failed':
    case 'llm_error':
    case 'llm_timeout':
      return 'Analysis failed';
    case 'rate_limited':
      return 'Too many requests';
    case 'quota_exceeded':
      return 'Quota exceeded';
    default:
      return 'Something went wrong';
  }
}
