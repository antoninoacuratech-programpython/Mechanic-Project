import { contrastRatio } from '@/theme/contrast';
import { paperTheme } from '@/theme/theme';
import { colors, statusColors } from '@/theme/tokens';

const AA_NORMAL_TEXT = 4.5;

describe('contraste WCAG AA', () => {
  it('calcula valores de referência', () => {
    expect(contrastRatio('#000000', '#FFFFFF')).toBeCloseTo(21, 0);
    expect(contrastRatio('#FFFFFF', '#FFFFFF')).toBeCloseTo(1, 5);
  });

  // Por isso o botão de acento leva texto grafite.
  it('texto branco sobre laranja fica abaixo de AA', () => {
    expect(contrastRatio(colors.white, colors.orange500)).toBeLessThan(3);
  });

  it.each([
    ['onPrimary sobre primary', paperTheme.colors.onPrimary, paperTheme.colors.primary],
    ['texto sobre fundo', colors.text, colors.background],
    ['texto secundário sobre fundo', colors.textMuted, colors.background],
    ['laranja de texto sobre branco', colors.orange700, colors.white],
    ['branco sobre grafite', colors.white, colors.navy900],
    ['branco sobre marinho (botão primário)', colors.white, colors.navy],
    ['título sobre o fundo', colors.navy900, colors.background],
    ['grafite sobre laranja (botão de acento)', colors.navy900, colors.orange500],
    ['item do menu', colors.onDark, colors.navy900],
    ['grupo do menu', colors.onDarkMuted, colors.navy900],
    ['item activo do menu', colors.white, colors.navy700],
    ['texto secundário sobre cinza', colors.textMuted, colors.gray100],
    ['segmento por escolher', colors.label, colors.gray200],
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
