import { axisTicks, compactValue } from '@/utils/chartScale';

describe('eixo dos gráficos', () => {
  it('contagens só com marcas inteiras', () => {
    expect(axisTicks(1, true)).toEqual([0, 1]);
    expect(axisTicks(2, true)).toEqual([0, 1, 2]);
    expect(axisTicks(12, true)).toEqual([0, 3, 6, 9, 12]);
  });

  it('a última marca cobre sempre o máximo', () => {
    for (const max of [1, 3, 7, 19, 101, 734_076, 1_291_030]) {
      const ticks = axisTicks(max, false);
      expect(ticks[ticks.length - 1]).toBeGreaterThanOrEqual(max);
      expect(ticks.length).toBeLessThanOrEqual(6);
    }
  });

  it('sem valores fica só o zero', () => {
    expect(axisTicks(0, true)).toEqual([0]);
  });

  it('valores curtos sem perder o zero das dezenas', () => {
    expect(compactValue(0)).toBe('0');
    expect(compactValue(250_000)).toBe('250 mil');
    expect(compactValue(1_250_000)).toBe('1,25 M');
    expect(compactValue(1_000_000)).toBe('1 M');
    expect(compactValue(100_000_000)).toBe('100 M');
  });
});
