import { Redirect, useLocalSearchParams } from 'expo-router';
import { useEffect, useState } from 'react';

import { pendingCampus } from '@/features/campus';

const SLUG = /^[A-Za-z0-9_-]{6,40}$/;

/**
 * An invite link (heloyu://invite/<slug>): remembered on the device, then the normal entry. The invite is
 * attributed after sign-in and the age check, and never skips eligibility or consent (LAN-05).
 */
export default function InviteLink() {
  const { slug } = useLocalSearchParams<{ slug: string }>();
  const [stored, setStored] = useState(false);
  useEffect(() => {
    const task = slug && SLUG.test(slug) ? pendingCampus.setInvite(slug) : Promise.resolve();
    void task.finally(() => setStored(true));
  }, [slug]);
  return stored ? <Redirect href="/" /> : null;
}
