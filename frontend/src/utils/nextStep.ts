import type { Invoice, OrderStatus, ServiceOrderDetail } from '@/types/api';

import { formatKz } from './format';

type StepOrder = Pick<ServiceOrderDetail, 'status' | 'total'> & {
  tasks: readonly Pick<ServiceOrderDetail['tasks'][number], 'status'>[];
  quotes: readonly Pick<ServiceOrderDetail['quotes'][number], 'status' | 'number' | 'total'>[];
};
type StepInvoice = Pick<Invoice, 'status' | 'balance' | 'credit_authorized'>;

export interface NextStep {
  text: string;
  /** Perfil que costuma dar o passo (a Direcção pode sempre). */
  who: string;
}

/** Resumo do próximo passo para listas, onde só se conhece o estado da OS. */
export const STEP_BY_STATUS: Partial<Record<OrderStatus, string>> = {
  ABERTA: 'Criar o orçamento',
  EM_DIAGNOSTICO: 'Terminar o diagnóstico',
  AGUARDANDO_APROVACAO: 'Aguardar a resposta do cliente',
  APROVADA: 'Atribuir tarefas e iniciar',
  EM_EXECUCAO: 'Concluir as tarefas',
  AGUARDANDO_PECAS: 'Retomar quando houver peças',
  CONTROLO_QUALIDADE: 'Fazer a inspecção final',
};

/**
 * O que falta fazer a seguir na OS e quem o faz, pelas mesmas regras da API.
 * `invoice`: documento em vigor; `null` se não há; `undefined` se o perfil não o vê.
 */
export function nextStep(order: StepOrder, invoice: StepInvoice | null | undefined): NextStep | null {
  switch (order.status) {
    case 'ABERTA':
    case 'EM_DIAGNOSTICO':
    case 'AGUARDANDO_APROVACAO': {
      const quote = order.quotes.find((q) => q.status === 'RASCUNHO' || q.status === 'ENVIADO');
      return {
        text: quote ? `Confirmar o orçamento ${quote.number} (${formatKz(quote.total)}) para o valor entrar na OS.` : 'Criar o orçamento e confirmá-lo.',
        who: 'Recepção',
      };
    }
    case 'APROVADA':
      return order.tasks.length === 0
        ? { text: 'Atribuir as tarefas aos mecânicos.', who: 'Chefe de oficina' }
        : { text: 'Iniciar a execução.', who: 'Chefe de oficina ou Mecânico' };
    case 'EM_EXECUCAO': {
      const left = order.tasks.filter((t) => t.status !== 'CONCLUIDA').length;
      return left > 0
        ? { text: `Concluir as tarefas (${left} por concluir).`, who: 'Mecânico' }
        : { text: 'Enviar para controlo de qualidade.', who: 'Chefe de oficina ou Mecânico' };
    }
    case 'AGUARDANDO_PECAS':
      return { text: 'Retomar a execução quando as peças chegarem.', who: 'Chefe de oficina ou Mecânico' };
    case 'CONTROLO_QUALIDADE':
      return { text: 'Fazer a inspecção final e registar a quilometragem de saída.', who: 'Chefe de oficina' };
    case 'CONCLUIDA':
      // A custo zero entrega-se sem documento de cobrança.
      if (Number(order.total) > 0) {
        if (invoice === undefined) return { text: 'Cobrar e entregar o veículo.', who: 'Caixa e Recepção' };
        if (invoice === null) return { text: 'Emitir o documento de cobrança.', who: 'Caixa' };
        if (invoice.status !== 'PAGA' && !invoice.credit_authorized) {
          return { text: `Receber o pagamento (${formatKz(invoice.balance)} em dívida).`, who: 'Caixa' };
        }
      }
      return { text: 'Entregar o veículo ao cliente.', who: 'Recepção' };
    default:
      return null;
  }
}
