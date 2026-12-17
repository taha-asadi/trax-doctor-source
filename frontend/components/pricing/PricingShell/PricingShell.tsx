'use client';

import { useState } from 'react';

import { PricingComparison } from '@/components/pricing/PricingComparison/PricingComparison';
import { PricingFaq } from '@/components/pricing/PricingFaq/PricingFaq';
import { PricingHero } from '@/components/pricing/PricingHero/PricingHero';
import { PricingTiers } from '@/components/pricing/PricingTiers/PricingTiers';
import { ProUpgradeModal } from '@/components/pricing/ProUpgradeModal/ProUpgradeModal';
import { StudioTeaser } from '@/components/pricing/StudioTeaser/StudioTeaser';
import { StudioWaitlistModal } from '@/components/buddy/StudioWaitlistModal/StudioWaitlistModal';

import styles from './PricingShell.module.css';

export type Cadence = 'monthly' | 'annual';

/**
 * Phase 5.4 / 5.4.1 — /pricing page shell. Client component because
 * the monthly/annual cadence toggle is shared state between the hero
 * (the toggle UI) and the tier cards (which read the cadence to
 * display $19/mo vs $190/yr after the 5.4.1 price drop).
 *
 * Studio is no longer a purchasable tier — it lives as an
 * informational teaser between the tier cards and the feature
 * comparison. Waitlist signups still flow through the existing
 * StudioWaitlistModal (and the same waitlist table the Buddy
 * "Adapt to a template" CTA uses).
 *
 * Owns:
 *   - cadence state (monthly | annual)
 *   - Pro upgrade modal open state (stub until Stripe in Phase 6)
 *   - Studio waitlist modal open state (opens from the teaser CTA)
 */
export function PricingShell() {
  const [cadence, setCadence] = useState<Cadence>('monthly');
  const [proModalOpen, setProModalOpen] = useState(false);
  const [studioModalOpen, setStudioModalOpen] = useState(false);

  return (
    <div className={styles.shell}>
      <PricingHero cadence={cadence} onCadenceChange={setCadence} />
      <PricingTiers
        cadence={cadence}
        onProClick={() => setProModalOpen(true)}
      />
      <StudioTeaser onJoinWaitlist={() => setStudioModalOpen(true)} />
      <PricingComparison />
      <PricingFaq />

      <ProUpgradeModal
        open={proModalOpen}
        onClose={() => setProModalOpen(false)}
      />
      <StudioWaitlistModal
        open={studioModalOpen}
        onClose={() => setStudioModalOpen(false)}
        source="studio_teaser_pricing"
      />
    </div>
  );
}
