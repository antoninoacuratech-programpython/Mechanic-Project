import { Redirect, Slot, usePathname } from 'expo-router';

import { FullScreenLoading } from '@/components/FullScreenLoading';
import { useAuth } from '@/contexts/AuthContext';
import { homeFor } from '@/navigation/destination';

// Ecrãs que funcionam com sessão aberta: links de e-mail e mudança de empresa.
const ALWAYS_OPEN = ['/accept-invite', '/reset-password', '/select-tenant'];

export default function AuthGroupLayout() {
  const { status, session } = useAuth();
  const pathname = usePathname();

  if (status === 'loading') return <FullScreenLoading />;
  if (status === 'signedIn' && !ALWAYS_OPEN.includes(pathname)) {
    const destination = homeFor(status, session);
    if (destination && destination !== pathname) return <Redirect href={destination} />;
  }
  if (status === 'signedOut' && pathname === '/select-tenant') {
    return <Redirect href="/login" />;
  }
  return <Slot />;
}
