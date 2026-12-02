import { Redirect, Slot } from 'expo-router';

import { FullScreenLoading } from '@/components/FullScreenLoading';
import { useAuth } from '@/contexts/AuthContext';
import { AppShell, type NavItem } from '@/navigation/AppShell';
import { homeFor } from '@/navigation/destination';

const ITEMS: NavItem[] = [
  { group: 'Principal', href: '/platform/tenants', path: '/platform/tenants', label: 'Empresas', icon: 'building' },
  { group: 'Principal', href: '/platform/plans', path: '/platform/plans', label: 'Planos', icon: 'tags' },
  { group: 'Gestão', href: '/platform/account', path: '/platform/account', label: 'A minha conta', icon: 'circle-user' },
];

/** Consola da plataforma: só Super Administrador (o backend aplica IsPlatformAdmin). */
export default function PlatformLayout() {
  const { status, session } = useAuth();
  if (status === 'loading') return <FullScreenLoading />;
  if (homeFor(status, session) !== '/platform/tenants') {
    return <Redirect href="/" />;
  }
  return (
    <AppShell items={ITEMS} context="Administração da plataforma">
      <Slot />
    </AppShell>
  );
}
