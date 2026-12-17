import Image from 'next/image';

import { deriveInitials } from '@/lib/auth/initials';

import styles from './UserAvatar.module.css';

export interface UserAvatarProps {
  /** Display name (from profiles.full_name or Google's name claim). */
  fullName?: string | null;
  /** Email — falls back source for initials when fullName is null. */
  email?: string | null;
  /** Image URL from Google OAuth or uploaded by the user. */
  avatarUrl?: string | null;
  /** Pixel size. 36 for nav, 72 for account header. */
  size?: number;
  /** Use the muted gray gradient for free-tier users. Default false (cyan→violet). */
  muted?: boolean;
  className?: string;
}

/**
 * Circular avatar — renders the image if avatarUrl is present, otherwise
 * a gradient circle with the user's initial. Sizes scale uniformly via
 * the `size` prop. Reference: auth-account.html lines 533-548.
 */
export function UserAvatar({
  fullName,
  email,
  avatarUrl,
  size = 36,
  muted = false,
  className,
}: UserAvatarProps) {
  const initials = deriveInitials({ fullName, email });
  const wrapClass = [styles.wrap, muted ? styles.muted : '', className ?? '']
    .filter(Boolean)
    .join(' ');

  return (
    <div
      className={wrapClass}
      style={{ width: size, height: size, fontSize: Math.round(size * 0.4) }}
      aria-label={fullName ?? email ?? 'User'}
    >
      {avatarUrl ? (
        <Image
          src={avatarUrl}
          alt=""
          width={size}
          height={size}
          className={styles.img}
          unoptimized
        />
      ) : (
        <span className={styles.initials}>{initials}</span>
      )}
    </div>
  );
}
