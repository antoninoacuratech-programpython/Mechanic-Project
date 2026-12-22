import { nextStep } from '@/utils/nextStep';

const base = { total: '42750.00', tasks: [], quotes: [] };
const text = (...args: Parameters<typeof nextStep>) => nextStep(...args)?.text;

describe('nextStep', () => {
  it('antes de confirmar: criar ou confirmar o orçamento', () => {
    expect(text({ ...base, status: 'ABERTA' }, null)).toBe('Criar o orçamento e confirmá-lo.');
    const quotes = [{ status: 'RASCUNHO', number: 'ORC-1', total: '42750.00' } as const];
    expect(text({ ...base, status: 'ABERTA', quotes }, null)).toBe('Confirmar o orçamento ORC-1 (42.750 Kz) para o valor entrar na OS.');
  });

  it('depois de confirmar: atribuir tarefas e só então iniciar', () => {
    expect(nextStep({ ...base, status: 'APROVADA' }, null)).toEqual({ text: 'Atribuir as tarefas aos mecânicos.', who: 'Chefe de oficina' });
    expect(text({ ...base, status: 'APROVADA', tasks: [{ status: 'PENDENTE' }] }, null)).toBe('Iniciar a execução.');
  });

  it('execução: tarefas por concluir, depois controlo de qualidade', () => {
    expect(text({ ...base, status: 'EM_EXECUCAO', tasks: [{ status: 'EM_CURSO' }, { status: 'CONCLUIDA' }] }, null)).toBe('Concluir as tarefas (1 por concluir).');
    expect(text({ ...base, status: 'EM_EXECUCAO', tasks: [{ status: 'CONCLUIDA' }] }, null)).toBe('Enviar para controlo de qualidade.');
  });

  it('concluída: cobrar, receber e só então entregar', () => {
    const done = { ...base, status: 'CONCLUIDA' } as const;
    const invoice = { status: 'PARCIAL', balance: '2750.00', credit_authorized: false } as const;
    expect(text(done, undefined)).toBe('Cobrar e entregar o veículo.');
    expect(text(done, null)).toBe('Emitir o documento de cobrança.');
    expect(text(done, invoice)).toBe('Receber o pagamento (2.750 Kz em dívida).');
    expect(text(done, { ...invoice, credit_authorized: true })).toBe('Entregar o veículo ao cliente.');
    expect(text(done, { ...invoice, status: 'PAGA', balance: '0' })).toBe('Entregar o veículo ao cliente.');
    expect(text({ ...done, total: '0.00' }, null)).toBe('Entregar o veículo ao cliente.');
  });

  it('entregue ou cancelada: não há próximo passo', () => {
    expect(nextStep({ ...base, status: 'ENTREGUE' }, null)).toBeNull();
    expect(nextStep({ ...base, status: 'CANCELADA' }, null)).toBeNull();
  });
});
