import { orderHeadline } from '@/utils/orderTotal';

const sent = { status: 'ENVIADO', total: '42750.00' } as const;

describe('orderHeadline', () => {
  it('sem nada aprovado, mostra o orçamento por confirmar', () => {
    expect(orderHeadline({ status: 'AGUARDANDO_APROVACAO', total: '0.00', items: [], quotes: [sent] })).toEqual({ value: '42750.00', pending: true });
  });

  it('com linhas aprovadas, mostra o total da OS mesmo com trabalho adicional por confirmar', () => {
    expect(orderHeadline({ status: 'EM_EXECUCAO', total: '10000.00', items: [{}], quotes: [sent] })).toEqual({ value: '10000.00', pending: false });
  });

  it('orçamento rejeitado, OS cancelada ou sem orçamento: total da OS', () => {
    const zero = { value: '0.00', pending: false };
    expect(orderHeadline({ status: 'ABERTA', total: '0.00', items: [], quotes: [{ status: 'REJEITADO', total: '42750.00' }] })).toEqual(zero);
    expect(orderHeadline({ status: 'CANCELADA', total: '0.00', items: [], quotes: [sent] })).toEqual(zero);
    expect(orderHeadline({ status: 'ABERTA', total: '0.00', items: [], quotes: [] })).toEqual(zero);
  });
});
