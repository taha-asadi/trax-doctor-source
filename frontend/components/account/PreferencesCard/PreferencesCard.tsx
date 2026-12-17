'use client';

import { useState, useTransition } from 'react';

import { updatePreferenceAction } from '@/lib/account/actions';

import styles from './PreferencesCard.module.css';

type PreferenceField =
  | 'email_notifications'
  | 'product_updates'
  | 'beta_features'
  | 'public_shares_enabled';

interface PreferenceRow {
  field: PreferenceField;
  title: string;
  desc: string;
  /** Pro-only — toggle disabled with a "PRO" pill for free users. */
  proOnly?: boolean;
}

interface PreferencesCardProps {
  isPro: boolean;
  initialValues: Record<PreferenceField, boolean>;
}

const ROWS: PreferenceRow[] = [
  {
    field: 'email_notifications',
    title: 'Email notifications',
    desc: 'Get an email when analysis completes',
  },
  {
    field: 'product_updates',
    title: 'Product updates & tips',
    desc: 'Occasional emails about new features and producer tips',
  },
  {
    field: 'public_shares_enabled',
    title: 'Public share links',
    desc: 'Allow creating shareable public links to analyses',
  },
  {
    field: 'beta_features',
    title: 'Beta features',
    desc: 'Try TRAX Remix and new features before public launch',
    proOnly: true,
  },
];

export function PreferencesCard({ isPro, initialValues }: PreferencesCardProps) {
  // Optimistic local copy. We mirror the canonical state in profiles via
  // the server action; updates take effect immediately in the UI and
  // revert on action failure.
  const [values, setValues] = useState(initialValues);
  const [, startTransition] = useTransition();

  const handleToggle = (field: PreferenceField, currentDisabled: boolean) => {
    if (currentDisabled) return;
    const next = !values[field];
    const prev = values[field];
    setValues({ ...values, [field]: next });
    startTransition(async () => {
      try {
        await updatePreferenceAction(field, next);
      } catch {
        setValues({ ...values, [field]: prev });
      }
    });
  };

  return (
    <div className={styles.card}>
      {ROWS.map((row) => {
        const disabled = row.proOnly === true && !isPro;
        const on = values[row.field];
        return (
          <div key={row.field} className={`${styles.row} ${disabled ? styles.rowDisabled : ''}`}>
            <div className={styles.label}>
              <div className={styles.title}>
                {row.title}
                {disabled ? <span className={styles.proPill}>PRO</span> : null}
              </div>
              <div className={styles.desc}>
                {disabled ? 'Available with Pro subscription' : row.desc}
              </div>
            </div>
            <button
              type="button"
              role="switch"
              aria-checked={on}
              aria-label={row.title}
              className={`${styles.toggle} ${on ? styles.toggleOn : ''}`}
              onClick={() => handleToggle(row.field, disabled)}
              disabled={disabled}
            />
          </div>
        );
      })}
    </div>
  );
}
