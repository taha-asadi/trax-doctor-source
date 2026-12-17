'use server';

import { redirect } from 'next/navigation';

import { createClient } from '@/lib/supabase/server';

/**
 * Server action for sign-out. Drops the Supabase session cookies and
 * routes back to the marketing landing. Imported by both AppNav (header
 * dropdown) and the account page's danger zone.
 */
export async function signOutAction() {
  const supabase = await createClient();
  await supabase.auth.signOut();
  redirect('/');
}
