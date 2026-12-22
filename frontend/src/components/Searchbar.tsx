import type { ComponentProps } from 'react';
import { StyleSheet } from 'react-native';
import { Searchbar as PaperSearchbar } from 'react-native-paper';

import { fontFamily } from '@/theme/fonts';
import { colors, radius } from '@/theme/tokens';

/** Campo de pesquisa com a altura e o contorno dos outros campos. */
export function Searchbar({ style, inputStyle, ...rest }: ComponentProps<typeof PaperSearchbar>) {
  return (
    <PaperSearchbar
      accessibilityLabel={rest.placeholder}
      iconColor={colors.textMuted}
      placeholderTextColor={colors.textMuted}
      {...rest}
      elevation={0}
      style={[styles.bar, style]}
      inputStyle={[styles.input, inputStyle]}
    />
  );
}

const styles = StyleSheet.create({
  bar: { height: 44, borderRadius: radius.sm + 2, borderWidth: 1, borderColor: colors.borderStrong, backgroundColor: colors.white },
  input: { minHeight: 0, height: 42, fontSize: 14, fontFamily: fontFamily(400), color: colors.text },
});
