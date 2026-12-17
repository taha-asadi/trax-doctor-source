import { AppNav } from '@/components/marketing/AppNav/AppNav';
import { Starfield } from '@/components/brand/Starfield/Starfield';

/**
 * Layout for the (app) route group. Renders the authenticated AppNav
 * over the same Starfield backdrop. Route protection happens in
 * middleware; this layout assumes the user is signed in.
 */
export default async function AppLayout({ children }: { children: React.ReactNode }) {
  return (
    <>
      <Starfield />
      <AppNav />
      {children}
    </>
  );
}
