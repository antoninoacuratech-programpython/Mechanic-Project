import { contrastRatio } from '@/theme/contrast';
import { paperTheme } from '@/theme/theme';
import { colors, statusColors } from '@/theme/tokens';

const AA_NORMAL_TEXT = 4.5;

describe('contraste WCAG AA (RNF-16)', () => {
  it('calcula valores de referência', () => {
    expect(contrastRatio('#000000', '#FFFFFF')).toBeCloseTo(21, 0);
    expect(contrastRatio('#FFFFFF', '#FFFFFF')).toBeCloseTo(1, 5);
  });

  // O guia SysMach (§2.5) aceita branco sobre laranja só no botão de acento:
  // semibold, maiúsculas, ≥ 12 px e nunca como única acção crítica.
  it('texto branco sobre laranja fica abaixo de AA (uso restrito ao botão de acento)', () => {
    expect(contrastRatio(colors.white, colors.orange500)).toBeLessThan(3);
  });

  it.each([
    ['onPrimary sobre primary', paperTheme.colors.onPrimary, paperTheme.colors.primary],
    ['texto sobre fundo', colors.text, colors.background],
    ['texto secundário sobre fundo', colors.textMuted, colors.background],
    ['laranja de texto sobre branco', colors.orange700, colors.white],
    ['branco sobre grafite', colors.white, colors.navy900],
    ['branco sobre marinho (botão primário)', colors.white, colors.navy],
    ['texto sobre o topbar', colors.navy900, colors.header],
    ['rótulos de campos sobre branco', colors.label, colors.white],
    ['texto secundário sobre branco', colors.textMuted, colors.white],
    ['erro sobre branco', colors.error, colors.white],
  ])('%s cumpre AA', (_label, foreground, background) => {
    expect(contrastRatio(foreground, background)).toBeGreaterThanOrEqual(AA_NORMAL_TEXT);
  });

  it.each(Object.entries(statusColors))('estado %s cumpre AA', (_tone, pair) => {
    expect(contrastRatio(pair.text, pair.background)).toBeGreaterThanOrEqual(AA_NORMAL_TEXT);
  });
});
