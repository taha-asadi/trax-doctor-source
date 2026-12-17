'use client';

import { useState } from 'react';

import styles from './PricingFaq.module.css';

interface FaqItem {
  q: string;
  a: string;
}

const ITEMS: FaqItem[] = [
  {
    q: 'What is TRAX?',
    a: 'TRAX is an AI co-producer for electronic music producers. Upload your Ableton .als project and TRAX gives you the one-sentence diagnosis of what’s holding the track back, plus the quick win and the honest take. Plain English, mentor voice — like a respected pro who actually wants to help.',
  },
  {
    q: 'What file types does it accept?',
    a: 'Primary path: Ableton Live .als project files. You get the full diagnosis — section breakdown, dimension scores, prescribed actions with WHY/HOW/BEFORE→AFTER. Secondary: audio renders (.wav, .mp3, .flac) get the mix and master reports plus comparison to genre norms.',
  },
  {
    q: 'How is this different from Suno?',
    a: 'Suno generates tracks for you. TRAX analyzes the track you already made. Your ideas stay yours; TRAX tells you what the track is missing between your demo and a signed release. We’re an analyst and advisor, not a generator.',
  },
  {
    q: 'Can I cancel anytime?',
    a: 'Yes. No contracts, no commitment. Cancel from your account page and your tier drops back to Free at the end of the current billing cycle. You keep access to everything you’ve already analyzed.',
  },
  {
    q: 'What if I hit my limit?',
    a: 'Your analysis quota resets on the anniversary of your billing cycle. If you hit your free monthly limit early, Pro is $19/month (20 analyses, 30 chat messages per analysis) and you can cancel anytime. Free tier sees a contextual banner on the upload page + above the chat input when limits are reached.',
  },
  {
    q: 'Is my session data private?',
    a: 'Yes. Your .als files and analysis data are encrypted at rest and only accessible to you (and you alone — even our team needs explicit support access). We don’t use session data for model training. You can delete an analysis at any time and the file is wiped from storage.',
  },
  {
    q: 'What is TRAX Studio and when is it launching?',
    a: 'Studio is our upcoming flagship feature — an AI co-producer that takes your ideas and adapts them into curated Tasadi templates (Lange-style progressive, melodic trance, etc.). You bring the composition; Studio adapts the arrangement, mix prep, and signature choices to fit the template. Currently in development, launching to waitlist members first. Join the waitlist on this page to be notified.',
  },
];

/**
 * Phase 5.4 — six-question FAQ. Accordion pattern: only one item
 * open at a time. Uses native <details>/<summary> for accessibility +
 * keyboard navigation out of the box.
 */
export function PricingFaq() {
  // Track the currently-open item by question text. Setting to null
  // closes all. Setting to a question opens that one and (by
  // controlling the <details open={}>) closes the others.
  const [openQ, setOpenQ] = useState<string | null>(null);

  return (
    <section className={styles.section} aria-labelledby="pricing-faq-title">
      <header className={styles.head}>
        <div className={styles.eyebrow}>FAQ</div>
        <h2 id="pricing-faq-title" className={styles.headTitle}>
          The questions we hear most.
        </h2>
      </header>

      <ul className={styles.list}>
        {ITEMS.map((item) => (
          <li key={item.q} className={styles.item}>
            <details
              open={openQ === item.q}
              onToggle={(e) => {
                const isOpen = (e.currentTarget as HTMLDetailsElement).open;
                setOpenQ(isOpen ? item.q : null);
              }}
            >
              <summary className={styles.summary}>
                <span className={styles.q}>{item.q}</span>
                <span className={styles.toggleIcon} aria-hidden="true">
                  <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                    <polyline points="6 9 12 15 18 9" />
                  </svg>
                </span>
              </summary>
              <p className={styles.a}>{item.a}</p>
            </details>
          </li>
        ))}
      </ul>
    </section>
  );
}
