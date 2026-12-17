'use server';

import { revalidatePath } from 'next/cache';
import { redirect } from 'next/navigation';

import { signOutAction } from '@/lib/auth/actions';
import { createClient } from '@/lib/supabase/server';
import type { ProfilesRow } from '@/lib/supabase/types';

type PreferenceField =
  | 'email_notifications'
  | 'product_updates'
  | 'beta_features'
  | 'public_shares_enabled';

/**
 * Toggle one of the boolean preference flags on the user's profile.
 * RLS enforces user_id = auth.uid() so the .update() can't reach
 * another user's row even with a forged param.
 */
export async function updatePreferenceAction(
  field: PreferenceField,
  value: boolean,
): Promise<void> {
  const supabase = await createClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();
  if (!user) {
    throw new Error('Not authenticated');
  }

  // The hand-rolled Database types stub doesn't infer the Update branch
  // generically — cast via a typed local so we still get the field
  // restriction without leaking `any`.
  const patch = { [field]: value } as Partial<ProfilesRow>;
  const { error } = await supabase
    .from('profiles')
    .update(patch as never)
    .eq('id', user.id);
  if (error) throw error;

  revalidatePath('/account');
}

/**
 * Stubbed account deletion for Phase 2. The proper flow (delete from
 * auth.users + cascade + Stripe subscription cancellation) lands in
 * Phase 8. For now we sign the user out and revalidate; the actual
 * row deletion happens manually via the Supabase dashboard.
 *
 * TODO(phase-8): implement real cascading deletion via a privileged
 * server function using the service_role key.
 */
export async function deleteAccountAction(): Promise<void> {
  // No-op delete for Phase 2 — flagged in the UI as "coming soon".
  // Sign the user out so they're not stranded in a half-deleted state
  // once we wire the real deletion.
  await signOutAction();
  redirect('/');
}
