import type { StaffRole } from '@/types/api';

/** Perfis da equipa, do mais alto para o mais baixo (06_SECURITY.md §5). */
export const STAFF_ROLES: { value: StaffRole; label: string }[] = [
  { value: 'OWNER', label: 'Proprietário' },
  { value: 'ADMIN', label: 'Administrador' },
  { value: 'MANAGER', label: 'Gerente' },
  { value: 'WORKSHOP_CHIEF', label: 'Chefe de oficina' },
  { value: 'FINANCE', label: 'Financeiro' },
  { value: 'RECEPTIONIST', label: 'Recepcionista' },
  { value: 'MECHANIC', label: 'Mecânico' },
];

/** Perfis que, por omissão, vêem todas as oficinas (o backend aplica a mesma regra). */
export const COMPANY_WIDE_ROLES: StaffRole[] = ['OWNER', 'ADMIN'];
