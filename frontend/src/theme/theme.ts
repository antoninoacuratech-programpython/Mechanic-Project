import { MD3LightTheme, type MD3Theme } from 'react-native-paper';

import { fontFamily } from './fonts';
import { colors } from './tokens';

/**
 * Tema React Native Paper do SysMach (GUIA-DE-ESTILO.md §2).
 * - Primário marinho (acção principal); laranja é acento e foco.
 * - Tipografia Poppins com os pesos do guia por variante.
 */
// Nomes das variantes MD3 (o Paper tipa-os como enum; aqui basta o texto).
type Variant = string;
type Weight = 300 | 400 | 500 | 600 | 700;

/** Variante MD3 com Poppins no peso pedido (e tamanho opcional do guia). */
function variant(name: Variant, weight: Weight, size?: number, lineHeight?: number) {
  const base = (MD3LightTheme.fonts as Record<string, object>)[name];
  return {
    ...base,
    fontFamily: fontFamily(weight),
    fontWeight: String(weight) as '400',
    letterSpacing: 0,
    ...(size ? { fontSize: size } : {}),
    ...(lineHeight ? { lineHeight } : {}),
  };
}

const fonts = {
  ...MD3LightTheme.fonts,
  default: { ...MD3LightTheme.fonts.default, fontFamily: fontFamily(400) },
  displayLarge: variant('displayLarge', 600),
  displayMedium: variant('displayMedium', 600),
  displaySmall: variant('displaySmall', 600),
  headlineLarge: variant('headlineLarge', 600),
  headlineMedium: variant('headlineMedium', 600),
  // H1 de página (22 px · 600) e H2 de secção (18 px · 600).
  headlineSmall: variant('headlineSmall', 600, 22, 30),
  titleLarge: variant('titleLarge', 600, 18, 26),
  titleMedium: variant('titleMedium', 500, 15, 22),
  titleSmall: variant('titleSmall', 600, 14, 20),
  // Corpo 14 px · 400; pequeno 12 px.
  bodyLarge: variant('bodyLarge', 400, 14, 22),
  bodyMedium: variant('bodyMedium', 400, 14, 21),
  bodySmall: variant('bodySmall', 400, 12, 18),
  // Label de campo 12 px · 500 (os botões têm estilo próprio em components/Button).
  labelLarge: variant('labelLarge', 500, 12, 18),
  labelMedium: variant('labelMedium', 500, 11, 16),
  labelSmall: variant('labelSmall', 500, 10, 14),
} as MD3Theme['fonts'];

export const paperTheme: MD3Theme = {
  ...MD3LightTheme,
  fonts,
  // Botões e inputs com raio 4 (MD3 usa roundness × 1 nos campos).
  roundness: 1,
  colors: {
    ...MD3LightTheme.colors,
    primary: colors.navy,
    onPrimary: colors.white,
    primaryContainer: colors.orange50,
    onPrimaryContainer: colors.navy900,
    secondary: colors.navy900,
    onSecondary: colors.white,
    secondaryContainer: colors.orange50,
    onSecondaryContainer: colors.navy900,
    tertiary: colors.orange500,
    // O Paper pinta os campos "outlined" com `background`: o guia pede campos
    // brancos (§4.2). O fundo menta das páginas vem dos tokens (Screen/AppShell).
    background: colors.white,
    onBackground: colors.text,
    surface: colors.white,
    onSurface: colors.text,
    surfaceVariant: colors.gray100,
    onSurfaceVariant: colors.label,
    outline: colors.borderStrong,
    outlineVariant: colors.border,
    error: colors.error,
    onError: colors.white,
    elevation: {
      ...MD3LightTheme.colors.elevation,
      level1: colors.white,
      level2: colors.white,
      level3: colors.white,
    },
  },
};
