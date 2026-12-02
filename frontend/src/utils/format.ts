/** Formatação pt-AO (07_UI_UX_GUIDELINES.md §7). Implementação própria e
 * determinística: não depende do suporte Intl do motor JavaScript. */

function groupThousands(integer: string): string {
  return integer.replace(/\B(?=(\d{3})+(?!\d))/g, '.');
}

/**
 * Moeda (GUIA-DE-ESTILO §6): valor e depois `Kz`, milhares com ponto e
 * decimais com vírgula — `185.400 Kz`, `1.234.567,50 Kz`. Os cêntimos só
 * aparecem quando existem. Aceita strings decimais da API.
 */
export function formatKz(value: string | number | null | undefined): string {
  if (value === null || value === undefined || value === '') return '—';
  const number = typeof value === 'number' ? value : Number(value);
  if (!Number.isFinite(number)) return '—';
  const negative = number < 0;
  const [integer, cents] = Math.abs(number).toFixed(2).split('.');
  const decimals = cents === '00' ? '' : `,${cents}`;
  return `${negative ? '-' : ''}${groupThousands(integer)}${decimals} Kz`;
}

function pad(value: number): string {
  return String(value).padStart(2, '0');
}

/** ISO (data ou data/hora) → `dd/mm/aaaa`, na hora local do aparelho. */
export function formatDate(iso: string | null | undefined): string {
  if (!iso) return '—';
  const onlyDate = /^\d{4}-\d{2}-\d{2}$/.exec(iso);
  if (onlyDate) {
    const [year, month, day] = iso.split('-');
    return `${day}/${month}/${year}`;
  }
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return '—';
  return `${pad(date.getDate())}/${pad(date.getMonth() + 1)}/${date.getFullYear()}`;
}

/** Limite de plano: `null` significa ilimitado. */
export function formatLimit(used: number, maximum: number | null): string {
  return maximum === null ? `${used} (ilimitado)` : `${used} de ${maximum}`;
}

/**
 * Quantidade de stock (3 casas na API) sem zeros à direita: `12`, `2,5`,
 * `1.250,125`; com `unit` acrescenta a unidade (`2,5 L`).
 */
export function formatQty(value: string | number | null | undefined, unit?: string): string {
  if (value === null || value === undefined || value === '') return '—';
  const number = typeof value === 'number' ? value : Number(value);
  if (!Number.isFinite(number)) return '—';
  const negative = number < 0;
  const [integer, decimals] = Math.abs(number).toFixed(3).split('.');
  const trimmed = decimals.replace(/0+$/, '');
  const text = `${negative ? '-' : ''}${groupThousands(integer)}${trimmed ? `,${trimmed}` : ''}`;
  return unit && unit !== 'UN' ? `${text} ${unit}` : text;
}

/** ISO data/hora → `dd/mm/aaaa hh:mm` (hora local). */
export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return '—';
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return '—';
  return `${formatDate(iso)} ${pad(date.getHours())}:${pad(date.getMinutes())}`;
}
