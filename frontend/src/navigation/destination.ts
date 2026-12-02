import type { Href } from 'expo-router';

import type { AuthStatus } from '@/contexts/AuthContext';
import type { Session } from '@/types/api';

/** Para onde vai o utilizador consoante o estado da sessão. */
export function homeFor(status: AuthStatus, session: Session | null): Href | null {
  if (status === 'loading') return null;
  if (status === 'signedOut' || !session) return '/login';
  return '/home';
}
