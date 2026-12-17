import styles from './Starfield.module.css';

/**
 * Twinkling-stars background. Renders once in the root layout, fixed
 * behind all content (z-index: 0).
 *
 * Positions are deterministic per (density, seed) so SSR and client
 * render identical markup with no hydration mismatch and no on-mount
 * flash. The mockup uses Math.random() at runtime; we use a small
 * mulberry32 PRNG so the visual feel is the same without the flicker.
 *
 * CSS animation (twinkle, 5s cubic-bezier) lives in the .module.css
 * file, ported verbatim from quantusphere-landing.html lines 84-95.
 */
interface StarfieldProps {
  /** Number of stars to render. Default 100 (matches mockup). */
  density?: number;
  /** Colors to pick from. Default = cyan / violet / pink / white (mockup palette). */
  colors?: readonly string[];
  /** Seed for deterministic positioning. Change to refresh the layout. */
  seed?: number;
}

const DEFAULT_COLORS = ['#00F0FF', '#9D4EDD', '#FF006E', '#FFFFFF'] as const;

/** mulberry32: fast deterministic PRNG. Good enough for cosmetic positioning. */
function makeRng(seed: number) {
  let s = seed >>> 0;
  return () => {
    s = (s + 0x6d2b79f5) >>> 0;
    let t = s;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export function Starfield({ density = 100, colors = DEFAULT_COLORS, seed = 17 }: StarfieldProps) {
  const rng = makeRng(seed);
  const stars = Array.from({ length: density }, () => {
    const size = rng() * 2 + 1;
    return {
      left: rng() * 100,
      top: rng() * 100,
      size,
      color: colors[Math.floor(rng() * colors.length)] ?? colors[0]!,
      opacity: rng() * 0.6 + 0.2,
      delay: rng() * 5,
      duration: rng() * 4 + 3,
    };
  });

  return (
    <div className={styles.field} aria-hidden="true">
      {stars.map((star, i) => (
        <span
          key={i}
          className={styles.star}
          style={
            {
              left: `${star.left}%`,
              top: `${star.top}%`,
              width: `${star.size}px`,
              height: `${star.size}px`,
              background: star.color,
              animationDelay: `${star.delay}s`,
              animationDuration: `${star.duration}s`,
              ['--star-opacity' as string]: star.opacity,
            } as React.CSSProperties
          }
        />
      ))}
    </div>
  );
}
