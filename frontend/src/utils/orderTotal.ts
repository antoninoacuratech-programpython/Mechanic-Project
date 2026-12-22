import type { ServiceOrderDetail } from '@/types/api';

type OrderTotals = Pick<ServiceOrderDetail, 'status' | 'total'> & {
  items: readonly unknown[];
  quotes: readonly Pick<ServiceOrderDetail['quotes'][number], 'status' | 'total'>[];
};

/**
 * Valor a mostrar no topo da OS. O total só soma linhas aprovadas; enquanto não houver
 * nenhuma, mostra o orçamento por confirmar (assinalado) em vez de um 0 Kz enganador.
 */
export function orderHeadline(order: OrderTotals): { value: string; pending: boolean } {
  const closed = ['CONCLUIDA', 'ENTREGUE', 'CANCELADA'].includes(order.status);
  const quote = order.quotes.find((q) => q.status === 'RASCUNHO' || q.status === 'ENVIADO');
  if (!closed && order.items.length === 0 && quote && Number(quote.total) > 0) return { value: quote.total, pending: true };
  return { value: order.total, pending: false };
}
