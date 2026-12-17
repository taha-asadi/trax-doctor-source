import { AuthNav } from '@/components/auth/AuthNav/AuthNav';
import { Starfield } from '@/components/brand/Starfield/Starfield';

/**
 * Layout for the (auth) route group. Renders the minimal AuthNav above
 * the auth card and keeps the cosmic Starfield in the background so the
 * pages don't feel visually disconnected from the marketing surface.
 *
 * No intro overlay, no page-reveal animation — auth surfaces are direct
 * by design.
 */
export default function AuthLayout({ children }: { children: React.ReactNode }) {
  return (
    <>
      <Starfield />
      <AuthNav />
      {children}
    </>
  );
}
