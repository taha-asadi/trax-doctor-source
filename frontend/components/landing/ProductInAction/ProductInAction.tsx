'use client';

import { motion, useInView, useReducedMotion } from 'framer-motion';
import { useRef } from 'react';

import styles from './ProductInAction.module.css';

const EASE = [0.22, 1, 0.36, 1] as const;

interface ChatTurn {
  role: 'user' | 'trax';
  text: string;
}

const CHAT: ChatTurn[] = [
  { role: 'user', text: 'Why does the drop feel less powerful than I want?' },
  {
    role: 'trax',
    text:
      "Your sub-bass is sitting around -14 dB while the kick is at -8 dB — they\'re fighting each other in the 50-80 Hz range. Sidechain the sub to the kick, or carve a 3-4 dB dip at 60 Hz on the bass. Reference tracks in melodic techno keep the kick dominant in that range; your mix splits the energy.",
  },
];

export function ProductInAction() {
  const ref = useRef<HTMLElement>(null);
  const reduced = useReducedMotion();
  const inView = useInView(ref, { once: true, margin: '-15% 0px -15% 0px' });

  return (
    <section ref={ref} id="in-action" className={styles.section} aria-labelledby="in-action-headline">
      <motion.div
        className={styles.intro}
        initial={{ opacity: 0, y: 30 }}
        animate={inView || reduced ? { opacity: 1, y: 0 } : {}}
        transition={{ duration: 0.9, ease: EASE }}
      >
        <span className={styles.eyebrow}>SEE IT IN ACTION</span>
        <h2 id="in-action-headline" className={styles.headline}>
          A verdict, then a conversation.
        </h2>
        <p className={styles.lede}>
          TRAX listens through your track in six dimensions, then explains what
          it heard — in plain English. Ask follow-ups. Get specifics. No music
          theory degree required.
        </p>
      </motion.div>

      <div className={styles.stage}>
        {/* Buddy verdict card — score orb + verdict prose */}
        <motion.div
          className={styles.verdictCard}
          initial={{ opacity: 0, y: 50 }}
          animate={inView || reduced ? { opacity: 1, y: 0 } : {}}
          transition={{ duration: 1.1, ease: EASE, delay: 0.15 }}
        >
          <div className={styles.cardChrome}>
            <span className={styles.chromeDot} />
            <span className={styles.chromeDot} />
            <span className={styles.chromeDot} />
            <span className={styles.chromeLabel}>trax/analyses · midnight_drive.als</span>
          </div>
          <div className={styles.verdictBody}>
            <div className={styles.scoreRow}>
              <div className={styles.scoreOrb}>
                <svg viewBox="0 0 100 100" className={styles.scoreSvg}>
                  <defs>
                    <linearGradient id="scoreGrad" x1="0%" y1="0%" x2="100%" y2="100%">
                      <stop offset="0%" stopColor="#00f0ff" />
                      <stop offset="100%" stopColor="#9d4edd" />
                    </linearGradient>
                  </defs>
                  <circle cx="50" cy="50" r="44" fill="none" stroke="rgba(255,255,255,0.08)" strokeWidth="6" />
                  <motion.circle
                    cx="50" cy="50" r="44" fill="none" stroke="url(#scoreGrad)" strokeWidth="6"
                    strokeLinecap="round"
                    strokeDasharray={`${2 * Math.PI * 44}`}
                    initial={{ strokeDashoffset: 2 * Math.PI * 44 }}
                    animate={inView || reduced ? { strokeDashoffset: 2 * Math.PI * 44 * (1 - 0.74) } : {}}
                    transition={{ duration: 1.6, ease: EASE, delay: 0.6 }}
                    transform="rotate(-90 50 50)"
                  />
                </svg>
                <div className={styles.scoreNumber}>
                  <span className={styles.scoreValue}>74</span>
                  <span className={styles.scoreLabel}>OVERALL</span>
                </div>
              </div>
              <div className={styles.scoreMeta}>
                <span className={styles.genreTag}>Melodic Techno</span>
                <span className={styles.bpmTag}>122 BPM · A minor</span>
              </div>
            </div>
            <p className={styles.verdictText}>
              <span className={styles.verdictAccent}>Strong groove and atmosphere</span>,
              but the mix is fighting itself. Your kick and sub are sharing the
              same 60 Hz pocket — that&apos;s why the drop loses its weight even
              though every element is in tune.
            </p>
            <div className={styles.actionsRow}>
              <button className={styles.primaryAction} type="button">
                <span>Tell me more</span>
                <span className={styles.actionSub}>Quick win + honest take</span>
              </button>
              <button className={styles.secondaryAction} type="button">
                Ask anything
              </button>
            </div>
          </div>
        </motion.div>

        {/* Ask TRAX chat card — typed messages with staggered reveal */}
        <motion.div
          className={styles.chatCard}
          initial={{ opacity: 0, y: 50 }}
          animate={inView || reduced ? { opacity: 1, y: 0 } : {}}
          transition={{ duration: 1.1, ease: EASE, delay: 0.35 }}
        >
          <div className={styles.chatHeader}>
            <div className={styles.chatHeaderDot} />
            <span className={styles.chatHeaderLabel}>Ask TRAX</span>
            <span className={styles.chatHeaderHint}>Live · knows your track</span>
          </div>
          <div className={styles.chatBody}>
            {CHAT.map((turn, i) => (
              <motion.div
                key={i}
                className={`${styles.bubbleRow} ${turn.role === 'user' ? styles.userRow : styles.traxRow}`}
                initial={{ opacity: 0, y: 18 }}
                animate={inView || reduced ? { opacity: 1, y: 0 } : {}}
                transition={{ duration: 0.7, ease: EASE, delay: 0.9 + i * 0.6 }}
              >
                <div className={styles.bubble}>
                  {turn.role === 'trax' ? (
                    <span className={styles.bubbleSpeaker}>TRAX</span>
                  ) : null}
                  <span className={styles.bubbleText}>{turn.text}</span>
                </div>
              </motion.div>
            ))}
            <motion.div
              className={styles.typingRow}
              initial={{ opacity: 0 }}
              animate={inView || reduced ? { opacity: 1 } : {}}
              transition={{ duration: 0.5, delay: 2.4 }}
            >
              <span className={styles.typingDot} />
              <span className={styles.typingDot} />
              <span className={styles.typingDot} />
            </motion.div>
          </div>
        </motion.div>
      </div>
    </section>
  );
}
