import { useId } from 'react';

import styles from './DoctorCharacter.module.css';

export type DoctorState = 'idle' | 'working' | 'presenting' | 'puzzled' | 'concerned' | 'sheepish';

interface DoctorCharacterProps {
  /** Emotional state. Default: 'idle'. */
  state?: DoctorState;
  /** Pixel size of the square container. Default 320 (mockup default). */
  size?: number;
  /** Render the floating Rx prescription pad. Default true for the full
   *  states (idle / working / presenting); false for the error states. */
  withPrescription?: boolean;
  /** Render the stethoscope (headphones around the neck). Default true
   *  for full states; auto-false for error states. */
  withStethoscope?: boolean;
  className?: string;
}

/**
 * The DJ-robot-doctor character. SVG markup ported verbatim from the
 * mockups:
 *   - idle / working / presenting: trax-doctor-mockup.html (full SVG)
 *   - puzzled:  quantusphere-errors-loading.html parse-failed state
 *   - concerned: quantusphere-errors-loading.html analysis-failed state
 *   - sheepish: quantusphere-history-share.html limit state
 *
 * The state prop selects which inner-SVG markup renders. Animation
 * speeds are tuned per state via CSS classes on the outer wrapper
 * (.state_working speeds up eye + mouth animation, .state_idle keeps
 * them slow, etc.).
 *
 * All defs (gradients, filters) are scoped with a per-instance useId
 * suffix so multiple doctors on the same page don't share defs.
 */
export function DoctorCharacter({
  state = 'idle',
  size = 320,
  withPrescription,
  withStethoscope,
  className,
}: DoctorCharacterProps) {
  const uid = useId().replace(/:/g, '');
  const headGlow = `headGlow-${uid}`;
  const visorGrad = `visorGrad-${uid}`;
  const eyeGlow = `eyeGlow-${uid}`;
  const glowFilter = `glow-${uid}`;

  const fullState = state === 'idle' || state === 'working' || state === 'presenting';

  // Default the optional flags from the state if the caller didn't pass them.
  const showPrescription = withPrescription ?? fullState;
  const showStethoscope = withStethoscope ?? fullState;

  const wrapperClass = [
    styles.wrap,
    styles[`state_${state}` as `state_${DoctorState}`],
    className ?? '',
  ]
    .filter(Boolean)
    .join(' ');

  return (
    <div className={wrapperClass} style={{ width: size, height: size }} aria-hidden="true">
      <svg viewBox="0 0 320 320" xmlns="http://www.w3.org/2000/svg">
        <defs>
          <radialGradient id={headGlow} cx="50%" cy="40%" r="50%">
            <stop offset="0%" stopColor="#0A1230" stopOpacity="1" />
            <stop offset="100%" stopColor="#050714" stopOpacity="1" />
          </radialGradient>
          <linearGradient id={visorGrad} x1="0%" y1="0%" x2="0%" y2="100%">
            {state === 'puzzled' ? (
              <>
                <stop offset="0%" stopColor="#FFB627" stopOpacity="0.9" />
                <stop offset="100%" stopColor="#FF006E" stopOpacity="0.5" />
              </>
            ) : state === 'concerned' ? (
              <>
                <stop offset="0%" stopColor="#FF006E" stopOpacity="0.9" />
                <stop offset="100%" stopColor="#9D4EDD" stopOpacity="0.5" />
              </>
            ) : (
              <>
                <stop offset="0%" stopColor="#00F0FF" stopOpacity="0.9" />
                <stop offset="50%" stopColor="#9D4EDD" stopOpacity="0.7" />
                <stop offset="100%" stopColor="#FF006E" stopOpacity="0.5" />
              </>
            )}
          </linearGradient>
          <radialGradient id={eyeGlow} cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="#00F0FF" stopOpacity="1" />
            <stop offset="100%" stopColor="#00F0FF" stopOpacity="0" />
          </radialGradient>
          <filter id={glowFilter}>
            <feGaussianBlur stdDeviation="3" result="blur" />
            <feMerge>
              <feMergeNode in="blur" />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>
        </defs>

        {showStethoscope ? <Stethoscope /> : null}

        <Head
          state={state}
          headGlowId={headGlow}
          visorGradId={visorGrad}
          glowFilterId={glowFilter}
        />

        {showPrescription ? <PrescriptionPad /> : null}
      </svg>
    </div>
  );
}

/** Stethoscope-as-headphones — wraps neck, chestpiece pulses violet. */
function Stethoscope() {
  return (
    <g>
      {/* Left earpiece */}
      <ellipse cx="80" cy="120" rx="18" ry="22" fill="#1a1f3a" stroke="#00F0FF" strokeWidth="1.5" />
      <ellipse cx="80" cy="120" rx="12" ry="16" fill="#050714" />
      <circle cx="80" cy="120" r="4" fill="#00F0FF" opacity="0.9">
        <animate attributeName="opacity" values="0.6;1;0.6" dur="2.4s" repeatCount="indefinite" />
      </circle>
      {/* Right earpiece */}
      <ellipse
        cx="240"
        cy="120"
        rx="18"
        ry="22"
        fill="#1a1f3a"
        stroke="#00F0FF"
        strokeWidth="1.5"
      />
      <ellipse cx="240" cy="120" rx="12" ry="16" fill="#050714" />
      <circle cx="240" cy="120" r="4" fill="#00F0FF" opacity="0.9">
        <animate
          attributeName="opacity"
          values="0.6;1;0.6"
          dur="2.4s"
          repeatCount="indefinite"
          begin="1.2s"
        />
      </circle>
      {/* Headband */}
      <path
        d="M 80 100 Q 160 60 240 100"
        fill="none"
        stroke="#00F0FF"
        strokeWidth="1.5"
        opacity="0.7"
      />
      {/* Stethoscope tubes */}
      <path
        d="M 80 142 Q 70 200 130 220 L 160 240"
        fill="none"
        stroke="#00F0FF"
        strokeWidth="1.2"
        opacity="0.5"
        strokeLinecap="round"
      />
      <path
        d="M 240 142 Q 250 200 190 220 L 160 240"
        fill="none"
        stroke="#00F0FF"
        strokeWidth="1.2"
        opacity="0.5"
        strokeLinecap="round"
      />
      {/* Chestpiece */}
      <circle cx="160" cy="260" r="14" fill="#1a1f3a" stroke="#00F0FF" strokeWidth="1.5" />
      <circle cx="160" cy="260" r="9" fill="#050714" />
      <circle cx="160" cy="260" r="4" fill="#9D4EDD" opacity="0.9">
        <animate attributeName="r" values="3;6;3" dur="2s" repeatCount="indefinite" />
      </circle>
    </g>
  );
}

/** Head shape + visor + eyes + mouth, swapping per state. */
function Head({
  state,
  headGlowId,
  visorGradId,
  glowFilterId,
}: {
  state: DoctorState;
  headGlowId: string;
  visorGradId: string;
  glowFilterId: string;
}) {
  // The error-state variants don't show the side panel lines or the
  // forehead status indicator, matching the mockup error designs.
  const isFullState = state === 'idle' || state === 'working' || state === 'presenting';

  // Per-state stroke + antenna color.
  const accent = state === 'puzzled' ? '#FFB627' : state === 'concerned' ? '#FF006E' : '#00F0FF';
  const antennaDot =
    state === 'concerned'
      ? '#FF006E'
      : state === 'puzzled'
        ? '#FFB627'
        : state === 'sheepish'
          ? '#FFB627'
          : '#FF006E';
  const antennaDotDur = state === 'puzzled' ? '0.8s' : '1.5s';
  const strokeW = isFullState ? '1.2' : '2';

  return (
    <g>
      {/* Antenna */}
      <line
        x1="160"
        y1="40"
        x2="160"
        y2="60"
        stroke={accent}
        strokeWidth={isFullState ? '1.5' : '3'}
        strokeLinecap="round"
      />
      <circle cx="160" cy="38" r={isFullState ? '3' : '4'} fill={antennaDot}>
        <animate
          attributeName="opacity"
          values="1;0.4;1"
          dur={antennaDotDur}
          repeatCount="indefinite"
        />
      </circle>

      {/* Head box */}
      <rect
        x="95"
        y="65"
        width="130"
        height="120"
        rx="22"
        fill={`url(#${headGlowId})`}
        stroke={accent}
        strokeWidth={strokeW}
      />
      {/* Visor */}
      <rect
        x="108"
        y="95"
        width="104"
        height="50"
        rx="14"
        fill={`url(#${visorGradId})`}
        opacity={isFullState ? '0.25' : '0.3'}
      />
      <rect
        x="108"
        y="95"
        width="104"
        height="50"
        rx="14"
        fill="none"
        stroke={accent}
        strokeWidth={isFullState ? '1' : '1.5'}
        opacity="0.7"
      />

      {/* Eyes — different per state */}
      <Eyes state={state} accent={accent} glowFilterId={glowFilterId} />

      {/* Mouth — different per state */}
      <Mouth state={state} accent={accent} />

      {/* Full-state extras: forehead status dot + side panel lines */}
      {isFullState ? (
        <>
          <circle cx="160" cy="80" r="2" fill="#00F5A0">
            <animate attributeName="opacity" values="1;0.3;1" dur="1.5s" repeatCount="indefinite" />
          </circle>
          <line
            x1="102"
            y1="158"
            x2="102"
            y2="175"
            stroke="#00F0FF"
            strokeWidth="0.8"
            opacity="0.5"
          />
          <line
            x1="218"
            y1="158"
            x2="218"
            y2="175"
            stroke="#00F0FF"
            strokeWidth="0.8"
            opacity="0.5"
          />
        </>
      ) : null}
    </g>
  );
}

function Eyes({
  state,
  accent,
  glowFilterId,
}: {
  state: DoctorState;
  accent: string;
  glowFilterId: string;
}) {
  if (state === 'puzzled') {
    // One eye larger, slight tilt to convey confusion.
    return (
      <g>
        <circle cx="138" cy="120" r="6" fill={accent} />
        <circle cx="184" cy="118" r="7" fill={accent} />
      </g>
    );
  }
  if (state === 'concerned') {
    return (
      <g>
        <circle cx="138" cy="120" r="6" fill={accent} />
        <circle cx="182" cy="120" r="6" fill={accent} />
      </g>
    );
  }
  if (state === 'sheepish') {
    return (
      <g>
        <circle cx="138" cy="120" r="7" fill={accent} />
        <circle cx="182" cy="120" r="7" fill={accent} />
      </g>
    );
  }

  // working: brisk left-right scanning (1.5s cycle) — leaning-forward feel.
  if (state === 'working') {
    return (
      <g>
        <circle cx="138" cy="120" r="6" fill={accent} filter={`url(#${glowFilterId})`}>
          <animate
            attributeName="cx"
            values="138;144;132;138"
            dur="1.5s"
            repeatCount="indefinite"
          />
        </circle>
        <circle cx="182" cy="120" r="6" fill={accent} filter={`url(#${glowFilterId})`}>
          <animate
            attributeName="cx"
            values="182;188;176;182"
            dur="1.5s"
            repeatCount="indefinite"
          />
        </circle>
        <rect x="130" y="119" width="60" height="2" fill="#050714" opacity="0">
          <animate
            attributeName="opacity"
            values="0;0;0;1;0"
            dur="3s"
            repeatCount="indefinite"
            keyTimes="0;0.85;0.88;0.93;1"
          />
        </rect>
      </g>
    );
  }

  // idle / presenting: slow horizontal scan (6s) + blink every 4s. Matches
  // the hero doctor SVG in quantusphere-landing.html (lines 2058-2068).
  return (
    <g>
      <circle cx="138" cy="120" r="6" fill={accent} filter={`url(#${glowFilterId})`}>
        <animate attributeName="cx" values="138;142;134;138" dur="6s" repeatCount="indefinite" />
      </circle>
      <circle cx="182" cy="120" r="6" fill={accent} filter={`url(#${glowFilterId})`}>
        <animate attributeName="cx" values="182;186;178;182" dur="6s" repeatCount="indefinite" />
      </circle>
      <rect x="130" y="119" width="60" height="2" fill="#050714" opacity="0">
        <animate
          attributeName="opacity"
          values="0;0;0;1;0"
          dur="4s"
          repeatCount="indefinite"
          keyTimes="0;0.85;0.88;0.93;1"
        />
      </rect>
    </g>
  );
}

function Mouth({ state, accent }: { state: DoctorState; accent: string }) {
  // idle + presenting: gentle smile (per HANDOFF §"State details" and
  // matches the hero doctor SVG in quantusphere-landing.html line 2074).
  if (state === 'idle' || state === 'presenting') {
    return (
      <path
        d="M 145 165 Q 160 170 175 165"
        fill="none"
        stroke={accent}
        strokeWidth="1.5"
        strokeLinecap="round"
        opacity="0.7"
      />
    );
  }
  if (state === 'puzzled') {
    return (
      <text
        x="160"
        y="172"
        fontFamily="serif"
        fontSize="22"
        fill={accent}
        textAnchor="middle"
        fontStyle="italic"
      >
        ?
      </text>
    );
  }
  if (state === 'concerned') {
    return (
      <path
        d="M 145 172 Q 160 166 175 172"
        fill="none"
        stroke={accent}
        strokeWidth="2"
        strokeLinecap="round"
        opacity="0.7"
      />
    );
  }
  if (state === 'sheepish') {
    return (
      <g>
        <path
          d="M 145 165 Q 160 175 175 165"
          fill="none"
          stroke={accent}
          strokeWidth="2"
          strokeLinecap="round"
          opacity="0.7"
        />
        {/* Pink tongue dot */}
        <circle cx="160" cy="170" r="2" fill="#FF006E" opacity="0.6" />
      </g>
    );
  }

  // Full states — audio-reactive bars. The 6 bars animate independently.
  // 'working' speeds these up via CSS class on the wrapper (multiplier on
  // `animation-duration`); 'idle' / 'presenting' leave them at base.
  const bars = [
    { x: 142, peak: 14, dur: 0.6, begin: 0, peakY: 154 },
    { x: 148, peak: 18, dur: 0.5, begin: 0.1, peakY: 152 },
    { x: 154, peak: 22, dur: 0.7, begin: 0.2, peakY: 150 },
    { x: 160, peak: 16, dur: 0.5, begin: 0.15, peakY: 153 },
    { x: 166, peak: 20, dur: 0.6, begin: 0.05, peakY: 151 },
    { x: 172, peak: 12, dur: 0.4, begin: 0.25, peakY: 155 },
  ];
  return (
    <g>
      {bars.map((b) => (
        <rect key={b.x} x={b.x} y="158" width="3" height="6" rx="1" fill={accent} opacity="0.7">
          <animate
            attributeName="height"
            values={`6;${b.peak};6`}
            dur={`${b.dur}s`}
            repeatCount="indefinite"
            begin={`${b.begin}s`}
          />
          <animate
            attributeName="y"
            values={`158;${b.peakY};158`}
            dur={`${b.dur}s`}
            repeatCount="indefinite"
            begin={`${b.begin}s`}
          />
        </rect>
      ))}
    </g>
  );
}

/** Floating Rx prescription pad, tilted slightly, gentle bob. */
function PrescriptionPad() {
  return (
    <g transform="translate(220, 200)">
      <animateTransform
        attributeName="transform"
        type="translate"
        values="220,200; 220,194; 220,200"
        dur="3.5s"
        repeatCount="indefinite"
      />
      <rect
        x="0"
        y="0"
        width="78"
        height="100"
        rx="6"
        fill="#fdf6e3"
        opacity="0.95"
        transform="rotate(8 39 50)"
      />
      <rect
        x="0"
        y="0"
        width="78"
        height="100"
        rx="6"
        fill="none"
        stroke="#FFB627"
        strokeWidth="0.8"
        transform="rotate(8 39 50)"
      />
      <text
        x="39"
        y="20"
        textAnchor="middle"
        fontFamily="Fraunces, serif"
        fontStyle="italic"
        fontSize="14"
        fill="#9D4EDD"
        transform="rotate(8 39 50)"
      >
        Rx
      </text>
      {/* Ruled lines */}
      <line
        x1="10"
        y1="32"
        x2="68"
        y2="32"
        stroke="#9BA3B5"
        strokeWidth="0.4"
        transform="rotate(8 39 50)"
      />
      <line
        x1="10"
        y1="42"
        x2="62"
        y2="42"
        stroke="#9BA3B5"
        strokeWidth="0.4"
        transform="rotate(8 39 50)"
      />
      <line
        x1="10"
        y1="52"
        x2="68"
        y2="52"
        stroke="#9BA3B5"
        strokeWidth="0.4"
        transform="rotate(8 39 50)"
      />
      <line
        x1="10"
        y1="62"
        x2="58"
        y2="62"
        stroke="#9BA3B5"
        strokeWidth="0.4"
        transform="rotate(8 39 50)"
      />
      {/* Scribble lines (the cure) */}
      <path
        d="M 12 30 Q 20 26 28 30 T 44 30"
        fill="none"
        stroke="#26215C"
        strokeWidth="1"
        strokeLinecap="round"
        transform="rotate(8 39 50)"
      />
      <path
        d="M 12 40 Q 25 36 38 40 T 58 40"
        fill="none"
        stroke="#26215C"
        strokeWidth="1"
        strokeLinecap="round"
        transform="rotate(8 39 50)"
      />
      <path
        d="M 12 50 Q 22 46 32 50 T 50 50"
        fill="none"
        stroke="#26215C"
        strokeWidth="1"
        strokeLinecap="round"
        transform="rotate(8 39 50)"
      />
    </g>
  );
}
