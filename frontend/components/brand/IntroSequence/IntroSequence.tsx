'use client';

import { useAnimate } from 'framer-motion';
import { useEffect, useRef, useState } from 'react';

import { QuantusphereLogo } from '@/components/brand/QuantusphereLogo/QuantusphereLogo';

import styles from './IntroSequence.module.css';

// Versioned so we can bump it (qs-intro-seen-v2, ...) to force everyone to
// see the cinematic again if we ever redesign it. The same key is read by
// the inline pre-hydration script in app/layout.tsx that toggles
// `html.intro-skipped` before paint.
const STORAGE_KEY = 'qs-intro-seen-v1';

// Cumulative timeline from page load. Matches HANDOFF Section 4 §"Animation
// Timings (Intro Sequence)" and the mockup CSS at quantusphere-landing.html
// lines 126-249. All numbers in milliseconds.
const TIMING = {
  textFadeOut: 2200,
  logoFlyToNav: 2500,
  flightDuration: 1000,
} as const;

// cubic-bezier(0.65, 0, 0.35, 1) — matches --ease-spring on the
// mockup's .intro-logo.flying transition.
const SPRING_EASE: [number, number, number, number] = [0.65, 0, 0.35, 1];

export interface IntroSequenceProps {
  /** Fires once the logo has reached the nav and the overlay has dismissed. */
  onComplete?: () => void;
  /** Eyebrow + headline above the status pulse. */
  productLabel?: { brand: string; product: string };
  /** Bottom-line status text under the green dot. */
  statusText?: string;
  /** If true (default), skip the cinematic on repeat visits via localStorage. */
  skipIfSeen?: boolean;
}

type Phase = 'materialize' | 'fading' | 'flying' | 'done';

export function IntroSequence({
  onComplete,
  productLabel = { brand: 'QUANTUSPHERE', product: 'TRAX Doctor' },
  statusText = 'An AI co-producer',
  skipIfSeen = true,
}: IntroSequenceProps) {
  // Framer scope wraps the whole overlay; `animate` targets refs imperatively.
  const [scope, animate] = useAnimate<HTMLDivElement>();
  const logoRef = useRef<HTMLDivElement>(null);
  const [phase, setPhase] = useState<Phase>('materialize');
  const [hidden, setHidden] = useState(false);

  useEffect(() => {
    let cancelled = false;

    // The pre-hydration script in app/layout.tsx sets `html.intro-skipped`
    // synchronously before paint when localStorage says we've seen the
    // intro. We re-check both signals here so the component path matches
    // the CSS path — no flash, no race.
    const skipClass =
      typeof document !== 'undefined' &&
      document.documentElement.classList.contains('intro-skipped');
    const seen =
      skipIfSeen &&
      typeof window !== 'undefined' &&
      window.localStorage.getItem(STORAGE_KEY) === '1';
    const reduced =
      typeof window !== 'undefined' &&
      window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    // Fast-skip path: the overlay was already `display:none` via the
    // global CSS rule, so nothing was painted. Just unmount and fire
    // onComplete immediately — the page reveal CSS is already overridden
    // to opacity:1 by the same global rule.
    if (skipClass || seen || reduced) {
      setHidden(true);
      onComplete?.();
      return;
    }

    const wait = (ms: number) =>
      new Promise<void>((resolve) => {
        const id = window.setTimeout(resolve, ms);
        return () => window.clearTimeout(id);
      });

    void (async () => {
      // Full sequence — text fades at 2.2s
      await wait(TIMING.textFadeOut);
      if (cancelled) return;
      setPhase('fading');

      // Logo starts flying at 2.5s
      await wait(TIMING.logoFlyToNav - TIMING.textFadeOut);
      if (cancelled) return;

      const target = document.getElementById('nav-logo-mark');
      const logo = logoRef.current;
      if (!target || !logo) {
        // Nav not mounted yet — bail gracefully.
        setPhase('done');
        await wait(400);
        if (cancelled) return;
        setHidden(true);
        onComplete?.();
        return;
      }

      const rect = target.getBoundingClientRect();
      const cx = rect.left + rect.width / 2;
      const cy = rect.top + rect.height / 2;
      const targetSize = rect.width;

      setPhase('flying');

      // CRITICAL: animate via layout properties (left/top/width/height +
      // margin-based centering), NOT transform. Per HANDOFF Section 11,
      // transform-based centering conflicts with animation-fill-mode.
      await animate(
        logo,
        {
          left: `${cx}px`,
          top: `${cy}px`,
          width: `${targetSize}px`,
          height: `${targetSize}px`,
          marginLeft: `${-targetSize / 2}px`,
          marginTop: `${-targetSize / 2}px`,
          filter: 'drop-shadow(0 0 6px rgba(0, 240, 255, 0.3))',
        },
        { duration: TIMING.flightDuration / 1000, ease: SPRING_EASE },
      );
      if (cancelled) return;

      setPhase('done');
      // Brief settle, then hide the overlay entirely.
      await wait(200);
      if (cancelled) return;
      setHidden(true);
      window.localStorage.setItem(STORAGE_KEY, '1');
      // Add the class for the rest of this session — handy if anything
      // else (route changes, in-page navigation) re-renders the chrome.
      document.documentElement.classList.add('intro-skipped');
      onComplete?.();
    })();

    return () => {
      cancelled = true;
    };
    // skipIfSeen + onComplete are stable across the component's lifetime in
    // practice; the effect is intentionally fire-once on mount.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if (hidden) return null;

  const overlayClasses = [
    styles.intro,
    phase === 'flying' || phase === 'done' ? styles.dimming : '',
    phase === 'done' ? styles.exit : '',
  ]
    .filter(Boolean)
    .join(' ');

  const textClasses = [
    styles.textStack,
    phase === 'fading' || phase === 'flying' || phase === 'done' ? styles.fade : '',
  ]
    .filter(Boolean)
    .join(' ');

  const logoClasses = [
    styles.introLogo,
    phase === 'flying' || phase === 'done' ? styles.flying : '',
  ]
    .filter(Boolean)
    .join(' ');

  return (
    <div ref={scope} className={overlayClasses} aria-hidden="true" data-intro-overlay>
      <div ref={logoRef} className={logoClasses}>
        <QuantusphereLogo size={260} glow="strong" spinning filtered className={styles.logoFill} />
      </div>
      <div className={textClasses}>
        <div className={styles.brand}>{productLabel.brand}</div>
        <ProductWordmark text={productLabel.product} />
        <div className={styles.status}>
          <span className={styles.dot} />
          <span className={styles.statusText}>{statusText}</span>
        </div>
      </div>
    </div>
  );
}

/** Splits "TRAX Doctor" → "TRAX" + <em>Doctor</em> for the gradient italic tail. */
function ProductWordmark({ text }: { text: string }) {
  const i = text.indexOf(' ');
  if (i < 0) {
    return <div className={styles.product}>{text}</div>;
  }
  const head = text.slice(0, i);
  const tail = text.slice(i + 1);
  return (
    <div className={styles.product}>
      {head} <em>{tail}</em>
    </div>
  );
}
