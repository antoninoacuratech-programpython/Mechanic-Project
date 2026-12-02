import { Redirect, Slot } from 'expo-router';

import { FullScreenLoading } from '@/components/FullScreenLoading';
import { useAuth } from '@/contexts/AuthContext';
import { AppShell, type NavItem } from '@/navigation/AppShell';
import { homeFor } from '@/navigation/destination';

// Menu da empresa (GUIA-DE-ESTILO §3.1): grupos e ícones FA6 do guia; cada item
// indica a permissão necessária (null = toda a equipa).
const ITEMS: (NavItem & { permission: string | null })[] = [
  { group: 'Principal', href: '/home', path: '/home', label: 'Painel', icon: 'gauge-high', permission: null },
  { group: 'Principal', href: '/orders', path: '/orders', label: 'Ordens de Serviço', icon: 'clipboard-list', permission: 'service_orders.view' },
  { group: 'Principal', href: '/quotes', path: '/quotes', label: 'Orçamentos', icon: 'file-invoice', permission: 'quotes.view' },
  { group: 'Principal', href: '/diagnostics', path: '/diagnostics', label: 'Diagnósticos', icon: 'stethoscope', permission: 'diagnostics.view' },
  { group: 'Principal', href: '/agenda', path: '/agenda', label: 'Agenda', icon: 'calendar-days', permission: 'appointments.view' },
  { group: 'Principal', href: '/inventory', path: '/inventory', label: 'Inventário', icon: 'boxes-stacked', permission: 'inventory.view' },
  { group: 'Cadastros', href: '/customers', path: '/customers', label: 'Clientes', icon: 'users', permission: 'customers.view' },
  { group: 'Cadastros', href: '/vehicles', path: '/vehicles', label: 'Veículos', icon: 'car', permission: 'vehicles.view' },
  { group: 'Cadastros', href: '/mechanics', path: '/mechanics', label: 'Mecânicos', icon: 'user-gear', permission: 'mechanics.view' },
  { group: 'Cadastros', href: '/team', path: '/team', label: 'Equipa', icon: 'users-gear', permission: 'users.view' },
  { group: 'Gestão', href: '/workshops', path: '/workshops', label: 'Oficinas', icon: 'warehouse', permission: 'workshops.view' },
  { group: 'Gestão', href: '/company', path: '/company', label: 'Configurações', icon: 'gear', permission: 'tenant.view' },
  { group: 'Gestão', href: '/account', path: '/account', label: 'A minha conta', icon: 'circle-user', permission: null },
];

/** Área da empresa: exige sessão com empresa activa (guarda de experiência). */
export default function CompanyAreaLayout() {
  const { status, session } = useAuth();
  // Durante o restauro da sessão não redirecciona: um link directo ou um
  // recarregamento em /team deve continuar em /team.
  if (status === 'loading') return <FullScreenLoading />;
  const destination = homeFor(status, session);
  if (destination !== '/home') {
    return <Redirect href={destination ?? '/'} />;
  }
  const membership = session!.active_membership!;
  const items = ITEMS.filter(
    (item) => item.permission === null || session!.permissions.includes(item.permission),
  );
  return (
    <AppShell items={items} context={`${membership.role_label} · ${membership.tenant.trade_name}`}>
      <Slot />
    </AppShell>
  );
}
