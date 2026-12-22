/**
 * Datas da agenda em hora local do dispositivo (a empresa trabalha em
 * Africa/Luanda). Funções puras: testadas em tests/utils/calendar.test.ts.
 */

export type CalendarView = 'day' | 'week' | 'month';

const WEEKDAYS = ['Domingo', 'Segunda', 'Terça', 'Quarta', 'Quinta', 'Sexta', 'Sábado'];
const MONTHS = [
  'janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho',
  'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro',
];

const pad = (n: number) => String(n).padStart(2, '0');

export function startOfDay(date: Date): Date {
  return new Date(date.getFullYear(), date.getMonth(), date.getDate());
}

export function addDays(date: Date, days: number): Date {
  return new Date(date.getFullYear(), date.getMonth(), date.getDate() + days);
}

/** Semana começa à segunda-feira. */
export function startOfWeek(date: Date): Date {
  const day = startOfDay(date);
  return addDays(day, -((day.getDay() + 6) % 7));
}

/** Intervalo [from, to) da vista que contém `anchor`. */
export function rangeFor(view: CalendarView, anchor: Date): { from: Date; to: Date } {
  if (view === 'day') {
    const from = startOfDay(anchor);
    return { from, to: addDays(from, 1) };
  }
  if (view === 'week') {
    const from = startOfWeek(anchor);
    return { from, to: addDays(from, 7) };
  }
  const from = new Date(anchor.getFullYear(), anchor.getMonth(), 1);
  return { from, to: new Date(anchor.getFullYear(), anchor.getMonth() + 1, 1) };
}

/** Avança/recua uma vista inteira (dia, semana ou mês). */
export function shift(view: CalendarView, anchor: Date, step: 1 | -1): Date {
  if (view === 'day') return addDays(anchor, step);
  if (view === 'week') return addDays(anchor, 7 * step);
  return new Date(anchor.getFullYear(), anchor.getMonth() + step, 1);
}

/** Chave AAAA-MM-DD em hora local. */
export function dayKey(date: Date): string {
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

export function formatTime(date: Date): string {
  return `${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

/** Dia da semana: "Terça". */
export function formatWeekday(date: Date): string {
  return WEEKDAYS[date.getDay()];
}

/** Mês abreviado: "dez". */
export function formatMonthShort(date: Date): string {
  return MONTHS[date.getMonth()].slice(0, 3);
}

export function formatDayLabel(date: Date): string {
  return `${WEEKDAYS[date.getDay()]}, ${pad(date.getDate())}/${pad(date.getMonth() + 1)}`;
}

export function formatRangeTitle(view: CalendarView, anchor: Date): string {
  const { from, to } = rangeFor(view, anchor);
  if (view === 'day') return `${formatDayLabel(from)}/${from.getFullYear()}`;
  if (view === 'month') return `${MONTHS[from.getMonth()]} ${from.getFullYear()}`;
  const last = addDays(to, -1);
  return `${pad(from.getDate())}/${pad(from.getMonth() + 1)} – ${pad(last.getDate())}/${pad(last.getMonth() + 1)}/${last.getFullYear()}`;
}

/** Junta "AAAA-MM-DD" e "HH:MM" numa data local; null se inválido. */
export function combineLocal(date: string, time: string): Date | null {
  const d = /^(\d{4})-(\d{2})-(\d{2})$/.exec(date.trim());
  const t = /^([01]\d|2[0-3]):([0-5]\d)$/.exec(time.trim());
  if (!d || !t) return null;
  const result = new Date(Number(d[1]), Number(d[2]) - 1, Number(d[3]), Number(t[1]), Number(t[2]));
  // Rejeita datas que o JS "corrige" (ex.: 31 de Fevereiro).
  return result.getDate() === Number(d[3]) ? result : null;
}

/**
 * Agrupa itens por dia local do início. `days` (opcional) garante uma entrada
 * para cada dia do intervalo, mesmo sem itens (vista semanal).
 */
export function groupByDay<T extends { start_at: string }>(
  items: T[],
  days?: { from: Date; to: Date },
): { key: string; date: Date; items: T[] }[] {
  const groups = new Map<string, { key: string; date: Date; items: T[] }>();
  if (days) {
    for (let d = days.from; d < days.to; d = addDays(d, 1)) {
      groups.set(dayKey(d), { key: dayKey(d), date: d, items: [] });
    }
  }
  for (const item of items) {
    const start = new Date(item.start_at);
    const key = dayKey(start);
    if (!groups.has(key)) groups.set(key, { key, date: startOfDay(start), items: [] });
    groups.get(key)!.items.push(item);
  }
  return [...groups.values()].sort((a, b) => a.date.getTime() - b.date.getTime());
}
