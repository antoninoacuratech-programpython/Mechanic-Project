import type { ServiceOrder } from '@/types/api';

type QueueOrder = Pick<ServiceOrder, 'priority' | 'promised_at' | 'received_at'>;

const PRIORITY_RANK: Record<ServiceOrder['priority'], number> = { URGENTE: 0, ALTA: 1, NORMAL: 2, BAIXA: 3 };

/** O prazo prometido ao cliente já passou. */
export function isLate(order: Pick<ServiceOrder, 'promised_at'>, now: Date): boolean {
  return order.promised_at !== null && new Date(order.promised_at) < now;
}

/** Ordem de trabalho: atrasados, depois por prioridade, prazo mais próximo e entrada mais antiga. */
export function sortWorkQueue<T extends QueueOrder>(orders: readonly T[], now: Date): T[] {
  const due = (o: T) => (o.promised_at ? new Date(o.promised_at).getTime() : Number.MAX_SAFE_INTEGER);
  return [...orders].sort(
    (a, b) =>
      Number(isLate(b, now)) - Number(isLate(a, now)) ||
      PRIORITY_RANK[a.priority] - PRIORITY_RANK[b.priority] ||
      due(a) - due(b) ||
      new Date(a.received_at).getTime() - new Date(b.received_at).getTime(),
  );
}
