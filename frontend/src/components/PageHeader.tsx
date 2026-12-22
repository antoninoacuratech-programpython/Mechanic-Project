import type { ReactNode } from 'react';
import { StyleSheet, View } from 'react-native';
import { Text } from 'react-native-paper';

import { useBreakpoint } from '@/hooks/useBreakpoint';
import { fontFamily } from '@/theme/fonts';
import { colors, spacing } from '@/theme/tokens';

import { AccentButtons } from './Button';

interface PageHeaderProps {
  title: string;
  /** Descrição curta por baixo do título. */
  subtitle?: string;
  actions?: ReactNode;
}

/**
 * Topo da página: título e descrição à esquerda, acções à direita
 * (botões "contained" em laranja de acento).
 */
export function PageHeader({ title, subtitle, actions }: PageHeaderProps) {
  const compact = useBreakpoint() !== 'lg';
  return (
    <View style={styles.bar}>
      <View style={styles.texts}>
        <Text style={[styles.title, compact && styles.titleCompact]} accessibilityRole="header">
          {title}
        </Text>
        {subtitle ? <Text style={styles.subtitle}>{subtitle}</Text> : null}
      </View>
      {actions ? (
        <AccentButtons>
          <View style={styles.actions}>{actions}</View>
        </AccentButtons>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  bar: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: spacing.lg,
    marginBottom: spacing.xs,
  },
  texts: { flexShrink: 1, gap: 2 },
  title: {
    fontSize: 26,
    lineHeight: 34,
    letterSpacing: -0.3,
    color: colors.navy900,
    fontFamily: fontFamily(600),
    fontWeight: '600',
  },
  titleCompact: { fontSize: 22, lineHeight: 30 },
  subtitle: { fontSize: 14, lineHeight: 21, color: colors.textMuted, maxWidth: 640 },
  actions: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm, alignItems: 'center' },
});
