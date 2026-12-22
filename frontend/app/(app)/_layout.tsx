import { Redirect, Slot, usePathname } from 'expo-router';

import { FullScreenLoading } from '@/components/FullScreenLoading';
import { NoAccess } from '@/components/NoAccess';
import { useAuth } from '@/contexts/AuthContext';
import { AppShell } from '@/navigation/AppShell';
import { homeFor } from '@/navigation/destination';
import { canOpen, menuFor } from '@/navigation/menu';

/** Área autenticada: exige sessão (guarda de experiência; o backend verifica tudo). */
export default function AppAreaLayout() {
  const { status, session } = useAuth();
  const pathname = usePathname();
  // Durante o restauro da sessão não redirecciona: um link directo ou um
  // recarregamento em /team deve continuar em /team.
  if (status === 'loading') return <FullScreenLoading />;
  const destination = homeFor(status, session);
  if (destination !== '/home') {
    return <Redirect href={destination ?? '/'} />;
  }
  return (
    <AppShell items={menuFor(session!.permissions)} context={session!.role_label}>
      {canOpen(pathname, session!.permissions) ? <Slot /> : <NoAccess />}
    </AppShell>
  );
}
