/**
 * Botão SysMach sobre o Button do Paper (mesma API).
 *
 * - contained → primário marinho (Guardar, Concluir…); dentro do topbar
 *   (`AccentButtons`) passa a acento laranja ("+ Nova OS"), com texto grafite para cumprir o contraste AA.
 * - outlined → contorno (branco, borda #CCCCCC, texto grafite).
 * - text → ghost (texto marinho).
 */
import { type ComponentProps, createContext, type ReactNode, useContext } from 'react';
import { StyleSheet } from 'react-native';
import { Button as PaperButton } from 'react-native-paper';

import { fontFamily } from '@/theme/fonts';
import { colors, radius } from '@/theme/tokens';

type Tone = 'default' | 'accent';
const ToneContext = createContext<Tone>('default');

/** Botões "contained" aqui dentro usam a cor de acento (acções de criar no topbar). */
export function AccentButtons({ children }: { children: ReactNode }) {
  return <ToneContext.Provider value="accent">{children}</ToneContext.Provider>;
}

type Props = ComponentProps<typeof PaperButton>;

export function Button({
  mode = 'text',
  buttonColor,
  textColor,
  style,
  labelStyle,
  contentStyle,
  compact,
  disabled,
  ...rest
}: Props) {
  const tone = useContext(ToneContext);
  let background = buttonColor;
  let foreground = textColor;
  if (mode === 'contained' && !disabled) {
    background = background ?? (tone === 'accent' ? colors.orange500 : colors.navy);
    foreground = foreground ?? (tone === 'accent' && !buttonColor ? colors.navy900 : colors.white);
  } else if (mode === 'outlined') {
    foreground = foreground ?? colors.navy900;
  } else if (mode === 'text') {
    foreground = foreground ?? colors.navy;
  }
  return (
    <PaperButton
      mode={mode}
      compact={compact}
      disabled={disabled}
      buttonColor={background}
      textColor={foreground}
      style={[styles.base, mode === 'outlined' && styles.outlined, style]}
      labelStyle={[styles.label, compact && styles.labelCompact, labelStyle]}
      contentStyle={[compact ? styles.contentCompact : styles.content, contentStyle]}
      {...rest}
    />
  );
}

const styles = StyleSheet.create({
  base: { borderRadius: radius.sm },
  outlined: { borderColor: colors.borderStrong, backgroundColor: colors.white },
  label: {
    fontFamily: fontFamily(600),
    fontWeight: '600',
    fontSize: 14,
    lineHeight: 20,
    letterSpacing: 0,
  },
  labelCompact: { fontSize: 13, marginHorizontal: 12 },
  content: { minHeight: 40 },
  contentCompact: { minHeight: 32 },
});
