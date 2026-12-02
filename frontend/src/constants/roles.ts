import type { Role } from '@/types/api';

/** Perfis da oficina (ADR-0019). */
export const ROLES: { value: Role; label: string; description: string }[] = [
  { value: 'ADMIN', label: 'Administrador', description: 'Acesso total: cadastros, equipa, produtos e dados da oficina.' },
  { value: 'RECEPTIONIST', label: 'Recepcionista', description: 'Clientes, veículos, orçamentos, serviços e entregas.' },
  { value: 'MECHANIC', label: 'Mecânico', description: 'Os seus orçamentos, serviços e diagnósticos.' },
];

export const ROLE_LABEL: Record<Role, string> = Object.fromEntries(
  ROLES.map((role) => [role.value, role.label]),
) as Record<Role, string>;
