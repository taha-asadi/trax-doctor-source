import { UserAvatar } from '@/components/auth/UserAvatar/UserAvatar';

import styles from './AccountHeader.module.css';

interface AccountHeaderProps {
  email: string;
  fullName: string | null;
  avatarUrl: string | null;
  isPro: boolean;
}

/** Top of the /account page — "Your account" title, email, avatar. */
export function AccountHeader({ email, fullName, avatarUrl, isPro }: AccountHeaderProps) {
  return (
    <div className={styles.header}>
      <div className={styles.left}>
        <h1 className={styles.title}>
          Your <em>account</em>
        </h1>
        <div className={styles.email}>{email}</div>
      </div>
      <UserAvatar
        fullName={fullName}
        email={email}
        avatarUrl={avatarUrl}
        size={72}
        muted={!isPro}
      />
    </div>
  );
}
