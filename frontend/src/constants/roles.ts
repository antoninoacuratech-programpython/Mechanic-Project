import type { Role } from '@/types/api';

/** Perfis da oficina (a autorização é sempre verificada no servidor). */
export const ROLES: { value: Role; label: string; plural: string; description: string }[] = [
  { value: 'ADMIN', label: 'Administrador', plural: 'Administradores', description: 'Proprietário: acesso total, dados da oficina e gestão de gerentes.' },
  { value: 'MANAGER', label: 'Gerente', plural: 'Gerentes', description: 'Gestão da operação: aprova descontos, compras e cancelamentos.' },
  { value: 'RECEPTIONIST', label: 'Recepcionista', plural: 'Recepcionistas', description: 'Recepção do veículo, clientes, orçamentos, aprovação e entrega.' },
  { value: 'WORKSHOP_CHIEF', label: 'Chefe de oficina', plural: 'Chefes de oficina', description: 'Diagnóstico, distribuição de tarefas, prazos e controlo de qualidade.' },
  { value: 'MECHANIC', label: 'Mecânico', plural: 'Mecânicos', description: 'As suas tarefas e diagnósticos; solicita peças.' },
  { value: 'WAREHOUSE', label: 'Armazém', plural: 'Armazém', description: 'Produtos, entradas, ajustes e saídas de peças por serviço.' },
  { value: 'CASHIER', label: 'Caixa', plural: 'Caixa', description: 'Facturação e pagamentos; consulta clientes, orçamentos e serviços.' },
];

export const ROLE_LABEL: Record<Role, string> = Object.fromEntries(
  ROLES.map((role) => [role.value, role.label]),
) as Record<Role, string>;

/** Perfis que só o Administrador pode atribuir ou gerir. */
export const ADMIN_ONLY_ROLES: Role[] = ['ADMIN', 'MANAGER'];

/** Perfis que um utilizador pode atribuir a outros. */
export function assignableRoles(actor: Role | undefined): Role[] {
  return ROLES.map((r) => r.value).filter((r) => actor === 'ADMIN' || !ADMIN_ONLY_ROLES.includes(r));
}
