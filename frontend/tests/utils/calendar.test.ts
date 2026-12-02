import {
  addDays,
  combineLocal,
  dayKey,
  formatRangeTitle,
  groupByDay,
  rangeFor,
  shift,
  startOfWeek,
} from '@/utils/calendar';

// Quarta-feira, 25 de Novembro de 2026, 15:30 (hora local).
const WED = new Date(2026, 10, 25, 15, 30);

describe('agenda — intervalos', () => {
  it('a semana começa à segunda-feira', () => {
    expect(dayKey(startOfWeek(WED))).toBe('2026-11-23');
    expect(dayKey(startOfWeek(new Date(2026, 10, 29)))).toBe('2026-11-23'); // domingo
  });

  it('calcula [from, to) de dia, semana e mês', () => {
    expect(rangeFor('day', WED)).toEqual({ from: new Date(2026, 10, 25), to: new Date(2026, 10, 26) });
    expect(dayKey(rangeFor('week', WED).to)).toBe('2026-11-30');
    const month = rangeFor('month', WED);
    expect(dayKey(month.from)).toBe('2026-11-01');
    expect(dayKey(month.to)).toBe('2026-12-01');
  });

  it('navega por vistas inteiras', () => {
    expect(dayKey(shift('day', WED, -1))).toBe('2026-11-24');
    expect(dayKey(shift('week', WED, 1))).toBe('2026-12-02');
    expect(dayKey(shift('month', new Date(2026, 11, 15), 1))).toBe('2027-01-01');
  });

  it('títulos legíveis', () => {
    expect(formatRangeTitle('month', WED)).toBe('novembro 2026');
    expect(formatRangeTitle('week', WED)).toBe('23/11 – 29/11/2026');
    expect(formatRangeTitle('day', WED)).toBe('Quarta, 25/11/2026');
  });
});

describe('agenda — formulário e agrupamento', () => {
  it('junta data e hora locais e rejeita valores inválidos', () => {
    expect(combineLocal('2026-11-25', '08:15')).toEqual(new Date(2026, 10, 25, 8, 15));
    expect(combineLocal('2026-02-31', '08:00')).toBeNull();
    expect(combineLocal('25/11/2026', '08:00')).toBeNull();
    expect(combineLocal('2026-11-25', '24:00')).toBeNull();
  });

  it('agrupa por dia local e preenche os dias vazios da semana', () => {
    const items = [
      { id: 'b', start_at: new Date(2026, 10, 25, 14).toISOString() },
      { id: 'a', start_at: new Date(2026, 10, 25, 9).toISOString() },
      { id: 'c', start_at: new Date(2026, 10, 27, 9).toISOString() },
    ];
    const week = rangeFor('week', WED);

    const groups = groupByDay(items, week);

    expect(groups).toHaveLength(7);
    expect(groups[2].items.map((i) => i.id)).toEqual(['b', 'a']); // ordem da API mantida
    expect(groups[4].items.map((i) => i.id)).toEqual(['c']);
    expect(groups[0].items).toEqual([]);
    expect(dayKey(addDays(week.from, 6))).toBe(groups[6].key);
  });
});
