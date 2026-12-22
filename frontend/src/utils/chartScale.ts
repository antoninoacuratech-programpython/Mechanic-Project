/** Marcas do eixo de valores, de 0 até à primeira marca redonda igual ou acima do máximo. */
export function axisTicks(max: number, wholeOnly: boolean, intervals = 5): number[] {
  if (!(max > 0)) return [0];
  const rough = max / intervals;
  const power = 10 ** Math.floor(Math.log10(rough));
  const factor = [1, 2, 2.5, 5, 10].find((f) => f * power >= rough * (1 - 1e-9)) ?? 10;
  // Contagens não têm meias unidades.
  const step = wholeOnly ? Math.max(1, Math.ceil(factor * power)) : factor * power;
  const count = Math.ceil(max / step - 1e-9);
  return Array.from({ length: count + 1 }, (_, i) => i * step);
}

/** 1 250 000 → "1,25 M"; para eixos e etiquetas, onde o valor completo não cabe. */
export function compactValue(value: number): string {
  const short = (n: number, unit: string) => `${n.toFixed(n < 10 ? 2 : 1).replace(/\.?0+$/, '').replace('.', ',')} ${unit}`;
  if (value >= 999_500) return short(value / 1_000_000, 'M');
  if (value >= 1_000) return short(value / 1_000, 'mil');
  return String(Math.round(value));
}
