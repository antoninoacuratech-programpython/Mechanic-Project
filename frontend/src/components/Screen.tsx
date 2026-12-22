import type { ReactNode } from 'react';
import { ScrollView, StyleSheet } from 'react-native';

import { useBreakpoint } from '@/hooks/useBreakpoint';
import { colors, layout, spacing } from '@/theme/tokens';

/** Área de conteúdo: margens, largura máxima e espaço entre cards. */
export function Screen({ children }: { children: ReactNode }) {
  const compact = useBreakpoint() !== 'lg';
  return (
    <ScrollView
      style={styles.scroll}
      contentContainerStyle={[styles.content, compact && styles.contentCompact]}
    >
      {children}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  scroll: { flex: 1, backgroundColor: colors.background },
  content: {
    paddingVertical: layout.contentPaddingY,
    paddingHorizontal: layout.contentPaddingX,
    gap: layout.cardGap,
    width: '100%',
    // Em ecrãs muito largos as linhas ficavam compridas demais para ler.
    maxWidth: 1440,
    alignSelf: 'center',
  },
  contentCompact: { paddingVertical: spacing.xl, paddingHorizontal: spacing.lg, gap: spacing.lg },
});
