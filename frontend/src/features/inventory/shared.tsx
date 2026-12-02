import { type StatusTone } from '@/theme/tokens';
import type { MovementType, ToolCondition } from '@/types/api';

export const MOVEMENT_TONE: Record<MovementType, StatusTone> = {
  ENTRADA: 'success',
  DEVOLUCAO: 'success',
  AJUSTE_POS: 'info',
  SAIDA: 'progress',
  AJUSTE_NEG: 'danger',
};

export const TOOL_TONE: Record<ToolCondition, StatusTone> = {
  OPERACIONAL: 'success',
  EM_REPARACAO: 'warning',
  AVARIADA: 'danger',
  ABATIDA: 'delivered',
};

export const TOOL_CONDITIONS: { value: ToolCondition; label: string }[] = [
  { value: 'OPERACIONAL', label: 'Operacional' },
  { value: 'EM_REPARACAO', label: 'Em reparação' },
  { value: 'AVARIADA', label: 'Avariada' },
  { value: 'ABATIDA', label: 'Abatida' },
];

/**
 * Converte o texto escrito (aceita vírgula decimal, `1.250,5` ou `1250.5`)
 * para o decimal da API. Devolve null se não for um número.
 */
export function toDecimal(text: string, { allowNegative = false } = {}): string | null {
  let value = text.trim().replace(/\s/g, '');
  if (!value) return null;
  if (value.includes(',')) value = value.replace(/\./g, '').replace(',', '.');
  const pattern = allowNegative ? /^-?\d+(\.\d+)?$/ : /^\d+(\.\d+)?$/;
  return pattern.test(value) ? value : null;
}
