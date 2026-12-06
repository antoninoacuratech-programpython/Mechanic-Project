import type { NavItem } from './AppShell';

type MenuEntry = NavItem & {
  /** Permissão exigida (basta uma, se for lista); sem permissão, o item é sempre visível. */
  permission?: string | string[];
};

// Ordem do processo da oficina: atendimento → oficina → armazém → administração.
// Os grupos aparecem pela ordem dos itens.
const ENTRIES: MenuEntry[] = [
  { group: 'Painéis', href: '/home', path: '/home', label: 'Painel', icon: 'gauge-high' },
  { group: 'Painéis', href: '/painel/recepcao', path: '/painel/recepcao', label: 'Painel Recepção', icon: 'bell-concierge', permission: 'dashboard.admin' },
  { group: 'Painéis', href: '/painel/mecanico', path: '/painel/mecanico', label: 'Painel Mecânicos', icon: 'screwdriver-wrench', permission: 'dashboard.admin' },
  { group: 'Atendimento', href: '/agenda', path: '/agenda', label: 'Agenda', icon: 'calendar-days', permission: 'appointments.view' },
  { group: 'Atendimento', href: '/customers', path: '/customers', label: 'Clientes', icon: 'users', permission: 'customers.view' },
  { group: 'Atendimento', href: '/vehicles', path: '/vehicles', label: 'Veículos', icon: 'car', permission: 'vehicles.view' },
  { group: 'Atendimento', href: '/quotes', path: '/quotes', label: 'Orçamentos', icon: 'file-invoice', permission: 'quotes.view' },
  { group: 'Atendimento', href: '/deliveries', path: '/deliveries', label: 'Entregar veículo', icon: 'car-side', permission: 'service_orders.deliver' },
  { group: 'Atendimento', href: '/caixa', path: '/caixa', label: 'Caixa', icon: 'cash-register', permission: 'billing.view' },
  { group: 'Oficina', href: '/orders', path: '/orders', label: 'Serviços', icon: 'clipboard-list', permission: 'service_orders.view' },
  { group: 'Oficina', href: '/diagnostics', path: '/diagnostics', label: 'Diagnósticos', icon: 'stethoscope', permission: 'diagnostics.view' },
  { group: 'Oficina', href: '/mechanics', path: '/mechanics', label: 'Equipa técnica', icon: 'user-gear', permission: 'mechanics.absences' },
  { group: 'Oficina', href: '/services', path: '/services', label: 'Tipos de serviço', icon: 'list-check', permission: 'catalog.manage' },
  { group: 'Armazém', href: '/inventory', path: '/inventory', label: 'Produtos e stock', icon: 'boxes-stacked', permission: 'inventory.view' },
  {
    group: 'Armazém',
    href: '/part-requests',
    path: '/part-requests',
    label: 'Pedidos de peças',
    icon: 'dolly',
    permission: ['inventory.issue', 'part_requests.validate', 'part_requests.create'],
  },
  { group: 'Armazém', href: '/purchases', path: '/purchases', label: 'Compras', icon: 'cart-shopping', permission: 'purchases.view' },
  { group: 'Armazém', href: '/suppliers', path: '/suppliers', label: 'Fornecedores', icon: 'truck', permission: 'suppliers.view' },
  { group: 'Armazém', href: '/low-stock', path: '/low-stock', label: 'Estoque baixo', icon: 'triangle-exclamation', permission: 'inventory.manage' },
  {
    group: 'Gestão',
    href: '/reports',
    path: '/reports',
    label: 'Relatórios',
    icon: 'chart-line',
    permission: ['reports.orders', 'reports.financial', 'reports.productivity', 'reports.inventory'],
  },
  { group: 'Gestão', href: '/hr', path: '/hr', label: 'Recursos humanos', icon: 'id-card', permission: 'hr.view' },
  { group: 'Gestão', href: '/audit', path: '/audit', label: 'Auditoria', icon: 'shield-halved', permission: 'audit.view' },
  { group: 'Administração', href: '/team', path: '/team', label: 'Utilizadores', icon: 'users-gear', permission: 'users.view' },
  { group: 'Administração', href: '/company', path: '/company', label: 'Dados da oficina', icon: 'gear', permission: 'oficina.change' },
  { group: 'Conta', href: '/account', path: '/account', label: 'A minha conta', icon: 'circle-user' },
];

/** Itens do menu visíveis com as permissões da sessão. */
export function menuFor(permissions: readonly string[]): NavItem[] {
  const allowed = (permission: MenuEntry['permission']) =>
    !permission || (Array.isArray(permission) ? permission.some((p) => permissions.includes(p)) : permissions.includes(permission));
  return ENTRIES.filter((entry) => allowed(entry.permission)).map(
    ({ permission: _permission, ...item }) => item,
  );
}
