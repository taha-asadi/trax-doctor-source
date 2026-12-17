import { useId } from 'react';

import styles from './AuthDoctor.module.css';

/**
 * Small head-only doctor variant used on the auth cards.
 *
 * SVG ported from quantusphere-auth-account.html lines 1155-1183. The
 * cyan glow halo + gentle eye-scan animation live entirely in the SVG +
 * CSS — no React state needed. useId() gives each instance its own
 * gradient defs so multiple AuthDoctors on the page don't collide.
 */
export function AuthDoctor() {
  const uid = useId().replace(/:/g, '');
  const headGradId = `auth-hg-${uid}`;
  const visorGradId = `auth-vg-${uid}`;

  return (
    <div className={styles.wrap} aria-hidden="true">
      <svg viewBox="0 0 320 320" xmlns="http://www.w3.org/2000/svg">
        <defs>
          <radialGradient id={headGradId} cx="50%" cy="40%" r="50%">
            <stop offset="0%" stopColor="#0A1230" />
            <stop offset="100%" stopColor="#050714" />
          </radialGradient>
          <linearGradient id={visorGradId} x1="0%" y1="0%" x2="0%" y2="100%">
            <stop offset="0%" stopColor="#00F0FF" stopOpacity="0.9" />
            <stop offset="100%" stopColor="#9D4EDD" stopOpacity="0.5" />
          </linearGradient>
        </defs>
        <line
          x1="160"
          y1="40"
          x2="160"
          y2="60"
          stroke="#00F0FF"
          strokeWidth="3"
          strokeLinecap="round"
        />
        <circle cx="160" cy="38" r="4" fill="#00F5A0">
          <animate attributeName="opacity" values="1;0.3;1" dur="1.5s" repeatCount="indefinite" />
        </circle>
        <rect
          x="95"
          y="65"
          width="130"
          height="120"
          rx="22"
          fill={`url(#${headGradId})`}
          stroke="#00F0FF"
          strokeWidth="2"
        />
        <rect
          x="108"
          y="95"
          width="104"
          height="50"
          rx="14"
          fill={`url(#${visorGradId})`}
          opacity="0.3"
        />
        <rect
          x="108"
          y="95"
          width="104"
          height="50"
          rx="14"
          fill="none"
          stroke="#00F0FF"
          strokeWidth="1.5"
          opacity="0.7"
        />
        <circle cx="138" cy="120" r="7" fill="#00F0FF">
          <animate attributeName="cx" values="138;142;134;138" dur="6s" repeatCount="indefinite" />
        </circle>
        <circle cx="182" cy="120" r="7" fill="#00F0FF">
          <animate attributeName="cx" values="182;186;178;182" dur="6s" repeatCount="indefinite" />
        </circle>
        <path
          d="M 145 165 Q 160 170 175 165"
          fill="none"
          stroke="#00F0FF"
          strokeWidth="2"
          strokeLinecap="round"
          opacity="0.7"
        />
      </svg>
    </div>
  );
}
