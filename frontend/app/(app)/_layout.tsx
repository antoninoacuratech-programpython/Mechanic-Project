import { Redirect, Slot } from 'expo-router';

import { FullScreenLoading } from '@/components/FullScreenLoading';
import { useAuth } from '@/contexts/AuthContext';
import { AppShell, type NavItem } from '@/navigation/AppShell';
import { homeFor } from '@/navigation/destination';
import type { Role } from '@/types/api';

// Menus por perfil (ADR-0019): cada perfil tem o seu painel e as suas secções.
// Os grupos aparecem pela ordem dos itens.
const PAINEL: NavItem = { group: 'Painéis', href: '/home', path: '/home', label: 'Painel', icon: 'gauge-high' };
const CONTA: NavItem = { group: 'Conta', href: '/account', path: '/account', label: 'A minha conta', icon: 'circle-user' };

const MENUS: Record<Role, NavItem[]> = {
  ADMIN: [
    PAINEL,
    { group: 'Painéis', href: '/painel/recepcao', path: '/painel/recepcao', label: 'Painel Recepção', icon: 'bell-concierge' },
    { group: 'Painéis', href: '/painel/mecanico', path: '/painel/mecanico', label: 'Painel Mecânico', icon: 'screwdriver-wrench' },
    { group: 'Operação', href: '/quotes', path: '/quotes', label: 'Orçamentos', icon: 'file-invoice' },
    { group: 'Operação', href: '/orders', path: '/orders', label: 'Serviços', icon: 'clipboard-list' },
    { group: 'Operação', href: '/diagnostics', path: '/diagnostics', label: 'Diagnósticos', icon: 'stethoscope' },
    { group: 'Operação', href: '/agenda', path: '/agenda', label: 'Agenda', icon: 'calendar-days' },
    { group: 'Cadastros', href: '/mechanics', path: '/mechanics', label: 'Mecânicos', icon: 'user-gear' },
    { group: 'Cadastros', href: '/team', path: '/team', label: 'Utilizadores', icon: 'users-gear' },
    { group: 'Cadastros', href: '/customers', path: '/customers', label: 'Clientes', icon: 'users' },
    { group: 'Cadastros', href: '/vehicles', path: '/vehicles', label: 'Veículos', icon: 'car' },
    { group: 'Cadastros', href: '/services', path: '/services', label: 'Tipos de serviço', icon: 'list-check' },
    { group: 'Cadastros', href: '/inventory', path: '/inventory', label: 'Produtos', icon: 'boxes-stacked' },
    { group: 'Consultar', href: '/low-stock', path: '/low-stock', label: 'Estoque baixo', icon: 'triangle-exclamation' },
    { group: 'Oficina', href: '/company', path: '/company', label: 'Dados da oficina', icon: 'gear' },
    CONTA,
  ],
  RECEPTIONIST: [
    PAINEL,
    { group: 'Atendimento', href: '/quotes', path: '/quotes', label: 'Orçamentos', icon: 'file-invoice' },
    { group: 'Atendimento', href: '/orders', path: '/orders', label: 'Serviços', icon: 'clipboard-list' },
    { group: 'Atendimento', href: '/deliveries', path: '/deliveries', label: 'Entregar veículo', icon: 'car-side' },
    { group: 'Atendimento', href: '/agenda', path: '/agenda', label: 'Agenda', icon: 'calendar-days' },
    { group: 'Atendimento', href: '/diagnostics', path: '/diagnostics', label: 'Diagnósticos', icon: 'stethoscope' },
    { group: 'Cadastros', href: '/customers', path: '/customers', label: 'Clientes', icon: 'users' },
    { group: 'Cadastros', href: '/vehicles', path: '/vehicles', label: 'Veículos', icon: 'car' },
    { group: 'Consultas', href: '/inventory', path: '/inventory', label: 'Produtos', icon: 'boxes-stacked' },
    CONTA,
  ],
  MECHANIC: [
    PAINEL,
    { group: 'Orçamentos e serviços', href: '/quotes', path: '/quotes', label: 'Orçamentos', icon: 'file-invoice' },
    { group: 'Orçamentos e serviços', href: '/orders', path: '/orders', label: 'Serviços', icon: 'clipboard-list' },
    { group: 'Orçamentos e serviços', href: '/diagnostics', path: '/diagnostics', label: 'Diagnósticos', icon: 'stethoscope' },
    CONTA,
  ],
};

/** Área autenticada: exige sessão (guarda de experiência; o backend verifica tudo). */
export default function AppAreaLayout() {
  const { status, session } = useAuth();
  // Durante o restauro da sessão não redirecciona: um link directo ou um
  // recarregamento em /team deve continuar em /team.
  if (status === 'loading') return <FullScreenLoading />;
  const destination = homeFor(status, session);
  if (destination !== '/home') {
    return <Redirect href={destination ?? '/'} />;
  }
  return (
    <AppShell items={MENUS[session!.role]} context={session!.role_label}>
      <Slot />
    </AppShell>
  );
}
