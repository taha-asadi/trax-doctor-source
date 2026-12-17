'use client';

import { useState } from 'react';

import styles from './AccountTabs.module.css';

const TABS = ['Subscription', 'Profile', 'Preferences', 'Privacy'] as const;

/**
 * Visual tab strip on the account page. Phase 2 keeps all sections
 * rendered as a single scrollable column; the tabs act as scroll
 * anchors via href="#section-id". Active state is local visual only.
 *
 * Phase 8 polish can wire IntersectionObserver to set the active tab
 * based on scroll position.
 */
export function AccountTabs() {
  const [active, setActive] = useState(0);

  return (
    <nav className={styles.tabs} aria-label="Account sections">
      {TABS.map((label, i) => (
        <a
          key={label}
          href={`#${label.toLowerCase()}`}
          className={`${styles.tab} ${i === active ? styles.active : ''}`}
          onClick={() => setActive(i)}
        >
          {label}
        </a>
      ))}
    </nav>
  );
}
