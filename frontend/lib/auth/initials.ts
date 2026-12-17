/**
 * Best-effort initials for the avatar fallback. Picks the first letter
 * of the user's display name when present, otherwise the first letter
 * of the local part of the email. Always returns a single uppercase
 * character (or 'Q' if the input is unusable).
 */
export function deriveInitials(args: { fullName?: string | null; email?: string | null }): string {
  const { fullName, email } = args;
  if (fullName) {
    const trimmed = fullName.trim();
    if (trimmed) {
      const ch = trimmed[0];
      if (ch) return ch.toUpperCase();
    }
  }
  if (email) {
    const local = email.split('@')[0]?.trim();
    if (local) {
      const ch = local[0];
      if (ch) return ch.toUpperCase();
    }
  }
  return 'Q';
}
