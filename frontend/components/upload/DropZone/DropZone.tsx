'use client';

import { useState } from 'react';

import styles from './DropZone.module.css';

export type DropZoneVariant = 'hero' | 'compact' | 'embedded';

export interface DropZoneProps {
  /** Fires once a file has passed type + size validation. Phase 1 is
   *  visual-only; callers that omit this still get the hover affordances. */
  onFile?: (file: File) => void;
  /** Allowed file extensions. Defaults to the project's six core types. */
  acceptedTypes?: readonly string[];
  /** Max upload size in megabytes. Default 500. */
  maxSizeMB?: number;
  /** Visual variant. Phase 1 only implements the 'hero' surface. */
  variant?: DropZoneVariant;
  className?: string;
}

const DEFAULT_TYPES = ['.als', '.wav', '.mp3', '.flac', '.aif', '.m4a'] as const;
const HERO_TYPE_CHIPS = ['.als', '.wav', '.mp3', '.flac'] as const;

/**
 * Drop zone for the landing hero. Phase 1 is visual-only — drag/drop +
 * click affordances render their hover/focus states but file handling
 * is stubbed. `onFile` is invoked once wired up.
 */
export function DropZone({
  onFile,
  acceptedTypes = DEFAULT_TYPES,
  maxSizeMB = 500,
  variant = 'hero',
  className,
}: DropZoneProps) {
  const [dragOver, setDragOver] = useState(false);

  const handleFile = (file: File) => {
    if (!onFile) return;
    const ext = '.' + file.name.split('.').pop()?.toLowerCase();
    if (!acceptedTypes.includes(ext)) return;
    if (file.size > maxSizeMB * 1024 * 1024) return;
    onFile(file);
  };

  const onDragOver = (e: React.DragEvent) => {
    e.preventDefault();
    setDragOver(true);
  };
  const onDragLeave = () => setDragOver(false);
  const onDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragOver(false);
    const file = e.dataTransfer.files[0];
    if (file) handleFile(file);
  };

  const onChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) handleFile(file);
  };

  const wrapperClass = [
    styles.zone,
    styles[`variant_${variant}` as const],
    dragOver ? styles.dragOver : '',
    className ?? '',
  ]
    .filter(Boolean)
    .join(' ');

  return (
    <label
      className={wrapperClass}
      onDragOver={onDragOver}
      onDragLeave={onDragLeave}
      onDrop={onDrop}
    >
      <input
        type="file"
        className={styles.input}
        accept={acceptedTypes.join(',')}
        onChange={onChange}
      />
      <div className={styles.inner}>
        <div className={styles.icon} aria-hidden="true">
          <svg
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.8"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <path d="M12 5v14M5 12l7-7 7 7" />
          </svg>
        </div>
        <div className={styles.content}>
          <div className={styles.title}>Drop your track here</div>
          <div className={styles.sub}>
            or <span className={styles.browse}>browse files</span>
            {' · '}free analysis, no signup needed
          </div>
        </div>
        <div className={styles.types} aria-hidden="true">
          {HERO_TYPE_CHIPS.map((t) => (
            <span key={t} className={styles.type}>
              {t}
            </span>
          ))}
        </div>
      </div>
    </label>
  );
}
