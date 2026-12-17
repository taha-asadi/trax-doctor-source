'use client';

import styles from './BuddyActions.module.css';

interface BuddyActionsProps {
  /** When true, all buttons render disabled — the verdict hasn't
   *  landed yet so there's nothing to expand or ask about. */
  disabled?: boolean;
  /** When true, the Tell Me More expansion is currently showing. The
   *  button stays mounted (so the slot doesn't shift) but its label
   *  swaps to "Collapse". */
  expansionOpen?: boolean;
  /** Tell Me More click handler. Lazy-fetches the expansion. */
  onTellMeMore: () => void;
  /** Collapse handler. Hides the expansion without unfetching. */
  onCollapseTellMeMore?: () => void;
  /** Ask Anything click handler. Smooth-scrolls to + focuses the chat
   *  input. */
  onAskAnything: () => void;
  /** Adapt to a Template click handler. Opens the Studio waitlist
   *  modal — Studio tier isn't built yet. */
  onAdaptToTemplate: () => void;
}

/**
 * Three primary actions sitting directly below THE BIG THING:
 *
 *   [Tell me more]    [Ask anything]    [Adapt to a template]
 *
 * Tell Me More is the only one that mutates page state inline (the
 * expansion appears beneath the verdict). Ask Anything is a focus
 * router into the chat input below. Adapt to Template opens the
 * Studio waitlist modal since Studio doesn't exist yet — it carries
 * a STUDIO badge so the producer knows the lock context.
 *
 * All three render disabled with a soft pulse while the verdict is
 * still being generated.
 */
export function BuddyActions({
  disabled = false,
  expansionOpen = false,
  onTellMeMore,
  onCollapseTellMeMore,
  onAskAnything,
  onAdaptToTemplate,
}: BuddyActionsProps) {
  // Single button slot for Tell Me More — same width whether expanded
  // or collapsed, just labels swap. Keeping the slot persistent
  // prevents the row from reflowing when the producer toggles it.
  const tellMeMoreLabel = expansionOpen ? 'Collapse' : 'Tell me more';
  const tellMeMoreSub = expansionOpen
    ? 'Hide quick win + honest take'
    : 'Quick win + honest take';
  const tellMeMoreOnClick = expansionOpen ? onCollapseTellMeMore : onTellMeMore;

  return (
    <div className={`${styles.row} ${disabled ? styles.disabledRow : ''}`}>
      <button
        type="button"
        className={`${styles.button} ${styles.tellMeMore} ${expansionOpen ? styles.tellMeMoreOpen : ''}`}
        onClick={tellMeMoreOnClick}
        disabled={disabled || (expansionOpen && !onCollapseTellMeMore)}
      >
        <span className={styles.label}>{tellMeMoreLabel}</span>
        <span className={styles.sub}>{tellMeMoreSub}</span>
      </button>

      <button
        type="button"
        className={`${styles.button} ${styles.askAnything}`}
        onClick={onAskAnything}
        disabled={disabled}
      >
        <span className={styles.label}>Ask anything</span>
        <span className={styles.sub}>About this track</span>
      </button>

      <button
        type="button"
        className={`${styles.button} ${styles.adaptTemplate}`}
        onClick={onAdaptToTemplate}
        disabled={disabled}
      >
        <span className={styles.label}>Adapt to a template</span>
        <span className={styles.sub}>Coming soon — join waitlist</span>
      </button>
    </div>
  );
}
