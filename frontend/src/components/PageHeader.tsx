import type { ReactNode } from 'react';
import { StyleSheet, View } from 'react-native';
import { Text } from 'react-native-paper';

import { useBreakpoint } from '@/hooks/useBreakpoint';
import { fontFamily } from '@/theme/fonts';
import { colors, layout, spacing } from '@/theme/tokens';

import { AccentButtons } from './Button';

interface PageHeaderProps {
  title: string;
  /** Descrição curta (leitores de ecrã); o topbar do guia mostra só o título. */
  subtitle?: string;
  actions?: ReactNode;
}

/**
 * Topbar SysMach (GUIA-DE-ESTILO.md §3.2): faixa menta de 88 px com
 * breadcrumb + H1 à esquerda e as acções da página à direita (botões
 * "contained" em laranja de acento). Ocupa a largura toda do conteúdo.
 */
export function PageHeader({ title, subtitle, actions }: PageHeaderProps) {
  const compact = useBreakpoint() !== 'lg';
  return (
    <View style={[styles.bar, compact && styles.barCompact]} accessibilityHint={subtitle}>
      <View style={styles.texts}>
        <Text style={styles.breadcrumb}>
          SysMach / <Text style={styles.current}>{title}</Text>
        </Text>
        <Text style={styles.title} accessibilityRole="header" numberOfLines={1}>
          {title}
        </Text>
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
  // Margens negativas: a faixa encosta às margens da área de conteúdo (Screen).
  bar: {
    minHeight: layout.topbarHeight,
    marginTop: -layout.contentPaddingY,
    marginHorizontal: -layout.contentPaddingX,
    marginBottom: spacing.sm,
    paddingHorizontal: layout.contentPaddingX,
    paddingVertical: spacing.md,
    backgroundColor: colors.header,
    flexDirection: 'row',
    flexWrap: 'wrap',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: spacing.md,
  },
  barCompact: {
    marginTop: -spacing.lg,
    marginHorizontal: -spacing.lg,
    paddingHorizontal: spacing.lg,
    minHeight: 72,
  },
  texts: { flexShrink: 1, gap: 2 },
  breadcrumb: { fontSize: 11, color: colors.textMuted, fontFamily: fontFamily(400) },
  current: { fontSize: 11, color: colors.orange700, fontFamily: fontFamily(500), fontWeight: '500' },
  title: {
    fontSize: 22,
    lineHeight: 30,
    color: colors.navy900,
    fontFamily: fontFamily(600),
    fontWeight: '600',
  },
  actions: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm, alignItems: 'center' },
});
