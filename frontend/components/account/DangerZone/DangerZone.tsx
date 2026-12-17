'use client';

import { useState, useTransition } from 'react';

import { deleteAccountAction } from '@/lib/account/actions';

import styles from './DangerZone.module.css';

/** "Delete account" callout. Phase 2 shows a confirmation dialog that
 *  signs the user out and stops short of actual row deletion (proper
 *  cascade lands in Phase 8). The dialog warns the user clearly. */
export function DangerZone() {
  const [open, setOpen] = useState(false);
  const [pending, startTransition] = useTransition();
  const [confirmText, setConfirmText] = useState('');

  const canConfirm = confirmText.trim().toLowerCase() === 'delete';

  const onConfirm = () => {
    if (!canConfirm || pending) return;
    startTransition(async () => {
      await deleteAccountAction();
    });
  };

  return (
    <>
      <div className={styles.zone}>
        <h3>Danger zone</h3>
        <p>
          Permanently delete your Quantusphere account and all your analyses. This action cannot be
          undone.
        </p>
        <button type="button" className={styles.btn} onClick={() => setOpen(true)}>
          Delete account
        </button>
      </div>

      {open ? (
        <div
          className={styles.backdrop}
          role="dialog"
          aria-modal="true"
          aria-labelledby="delete-account-title"
          onClick={() => !pending && setOpen(false)}
        >
          <div className={styles.dialog} onClick={(e) => e.stopPropagation()}>
            <h3 id="delete-account-title" className={styles.dialogTitle}>
              Delete account?
            </h3>
            <p className={styles.dialogBody}>
              This will sign you out immediately. Full account + analysis deletion lands in Phase 8
              — for now your data row is retained until we wire the cascade.
            </p>
            <p className={styles.dialogBody}>
              Type <strong>delete</strong> to confirm:
            </p>
            <input
              type="text"
              value={confirmText}
              onChange={(e) => setConfirmText(e.target.value)}
              className={styles.confirmInput}
              autoComplete="off"
              aria-label="Type delete to confirm"
              disabled={pending}
            />
            <div className={styles.dialogActions}>
              <button
                type="button"
                className={styles.cancelBtn}
                onClick={() => setOpen(false)}
                disabled={pending}
              >
                Cancel
              </button>
              <button
                type="button"
                className={styles.confirmBtn}
                onClick={onConfirm}
                disabled={!canConfirm || pending}
              >
                {pending ? 'Signing out…' : 'Yes, delete'}
              </button>
            </div>
          </div>
        </div>
      ) : null}
    </>
  );
}
