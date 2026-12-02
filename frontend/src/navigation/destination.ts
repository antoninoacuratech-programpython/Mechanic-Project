import type { Href } from 'expo-router';

import type { AuthStatus } from '@/contexts/AuthContext';
import type { Session } from '@/types/api';

/** Para onde vai o utilizador consoante o estado da sessão (02 §8). */
export function homeFor(status: AuthStatus, session: Session | null): Href | null {
  if (status === 'loading') return null;
  if (status === 'signedOut' || !session) return '/login';
  if (session.user.is_platform_admin) return '/platform/tenants';
  if (session.requires_tenant_selection || !session.active_membership) return '/select-tenant';
  return '/home';
}
