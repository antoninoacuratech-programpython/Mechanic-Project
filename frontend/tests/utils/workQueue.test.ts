import { isLate, sortWorkQueue } from '@/utils/workQueue';

const NOW = new Date('2026-12-22T10:00:00Z');
const order = (id: string, extra: object = {}) => ({
  id,
  priority: 'NORMAL' as const,
  promised_at: null as string | null,
  received_at: '2026-12-10T08:00:00Z',
  ...extra,
});

describe('fila de trabalho', () => {
  it('atrasado só com prazo já passado', () => {
    expect(isLate(order('a'), NOW)).toBe(false);
    expect(isLate(order('a', { promised_at: '2026-12-21T10:00:00Z' }), NOW)).toBe(true);
    expect(isLate(order('a', { promised_at: '2026-12-23T10:00:00Z' }), NOW)).toBe(false);
  });

  it('atrasados, urgentes, prazo mais próximo e entrada mais antiga, por esta ordem', () => {
    const rows = [
      order('recente', { received_at: '2026-12-20T08:00:00Z' }),
      order('antiga'),
      order('com-prazo', { promised_at: '2026-12-24T10:00:00Z' }),
      order('urgente', { priority: 'URGENTE' as const }),
      order('atrasada', { promised_at: '2026-12-20T10:00:00Z' }),
    ];
    expect(sortWorkQueue(rows, NOW).map((o) => o.id)).toEqual(['atrasada', 'urgente', 'com-prazo', 'antiga', 'recente']);
  });
});
