import { useId } from 'react';

import styles from './QuantusphereLogo.module.css';

export type QuantusphereLogoGlow = 'subtle' | 'strong' | 'none';

interface QuantusphereLogoProps {
  /** Pixel size of the container. Defaults: 36 for nav, 260 for the intro. */
  size?: number;
  /** Drop-shadow intensity. 'subtle' = nav, 'strong' = intro, 'none' = no glow. */
  glow?: QuantusphereLogoGlow;
  /** Render the qs-rings spin animation. Default true. */
  spinning?: boolean;
  /** Apply the Gaussian blur filter used in the intro size. Default false. */
  filtered?: boolean;
  /** Optional className for the outer wrapper. */
  className?: string;
  /**
   * Optional id on the wrapper. The IntroSequence reads the nav target's
   * bounding rect via #nav-logo-mark, so the nav instance sets id="nav-logo-mark".
   */
  id?: string;
}

/**
 * Quantusphere brand mark — 3 orbital ellipses around a glowing core.
 *
 * Renders an SVG with a unique gradient + filter id per instance so multiple
 * logos on the same page don't share defs. The rings spin via CSS (9s linear
 * infinite); the core pulses; each ellipse breathes its own opacity.
 */
export function QuantusphereLogo({
  size = 36,
  glow = 'subtle',
  spinning = true,
  filtered = false,
  className,
  id,
}: QuantusphereLogoProps) {
  // useId returns a stable per-instance suffix so coreId / glowId don't
  // collide when multiple logos render in the same page.
  const uid = useId().replace(/:/g, '');
  const coreId = `qs-core-${uid}`;
  const glowId = `qs-glow-${uid}`;

  const wrapperClass = [
    styles.wrap,
    spinning ? styles.spin : '',
    glow !== 'none' ? styles[`glow_${glow}`] : '',
    className ?? '',
  ]
    .filter(Boolean)
    .join(' ');

  const strokeWidth = size <= 48 ? 2 : 1.5;

  return (
    <div
      className={wrapperClass}
      style={{ width: size, height: size }}
      {...(id ? { id } : {})}
      aria-hidden="true"
    >
      <svg viewBox="0 0 100 100" xmlns="http://www.w3.org/2000/svg">
        <defs>
          <radialGradient id={coreId} cx="50%" cy="50%">
            <stop offset="0%" stopColor="#ffffff" stopOpacity="1" />
            <stop offset="40%" stopColor="#6ce8f5" stopOpacity="0.9" />
            <stop offset="100%" stopColor="#b794ff" stopOpacity="0" />
          </radialGradient>
          {filtered && (
            <filter id={glowId} x="-50%" y="-50%" width="200%" height="200%">
              <feGaussianBlur stdDeviation="0.8" result="blur" />
              <feMerge>
                <feMergeNode in="blur" />
                <feMergeNode in="SourceGraphic" />
              </feMerge>
            </filter>
          )}
        </defs>
        <g className={`qs-rings ${styles.rings}`} filter={filtered ? `url(#${glowId})` : undefined}>
          <ellipse
            className={`qs-ellipse ${styles.ellipse}`}
            cx="50"
            cy="50"
            rx="40"
            ry="14"
            fill="none"
            stroke="#6ce8f5"
            strokeWidth={strokeWidth}
            transform="rotate(-30 50 50)"
          />
          <ellipse
            className={`qs-ellipse ${styles.ellipse}`}
            cx="50"
            cy="50"
            rx="40"
            ry="14"
            fill="none"
            stroke="#b794ff"
            strokeWidth={strokeWidth}
            transform="rotate(30 50 50)"
          />
          <ellipse
            className={`qs-ellipse ${styles.ellipse}`}
            cx="50"
            cy="50"
            rx="40"
            ry="14"
            fill="none"
            stroke="#ff9ec7"
            strokeWidth={strokeWidth}
            transform="rotate(90 50 50)"
          />
        </g>
        <g className={`qs-core ${styles.core}`}>
          <circle cx="50" cy="50" r="14" fill={`url(#${coreId})`} opacity="0.6" />
          <circle cx="50" cy="50" r="10" fill={`url(#${coreId})`} />
          <circle cx="50" cy="50" r="4.5" fill="#ffffff" />
        </g>
      </svg>
    </div>
  );
}
