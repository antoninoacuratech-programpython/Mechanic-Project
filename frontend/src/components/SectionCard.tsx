import type { ReactNode } from 'react';
import { type StyleProp, StyleSheet, View, type ViewStyle } from 'react-native';
import { Text } from 'react-native-paper';

import { AppIcon } from '@/theme/icons';
import { fontFamily } from '@/theme/fonts';
import { colors, layout, radius, shadows, spacing } from '@/theme/tokens';

interface SectionCardProps {
  title: string;
  /** Ícone laranja à esquerda do título (nome FA6 ou do mapa de ícones). */
  icon?: string;
  /** Contagem ou etiqueta depois do título ("Hoje", "128"). */
  tag?: string | number;
  /** Acções à direita do cabeçalho (ex.: botão compacto). */
  right?: ReactNode;
  children: ReactNode;
  /** Sem padding no corpo (tabelas encostadas às margens). */
  flush?: boolean;
  style?: StyleProp<ViewStyle>;
}

/**
 * Card de secção: fundo branco, contorno suave e cabeçalho com ícone de
 * acento, título e contagem.
 */
export function SectionCard({ title, icon, tag, right, children, flush, style }: SectionCardProps) {
  return (
    <View style={[styles.card, style]}>
      <View style={styles.header}>
        {icon ? <AppIcon name={icon} size={15} color={colors.orange500} /> : null}
        <Text style={styles.title} accessibilityRole="header" numberOfLines={1}>
          {title}
        </Text>
        {tag !== undefined && tag !== null && tag !== '' ? (
          <View style={styles.tag}>
            <Text style={styles.tagText}>{tag}</Text>
          </View>
        ) : null}
        <View style={styles.spacer} />
        {right}
      </View>
      <View style={flush ? undefined : styles.body}>{children}</View>
    </View>
  );
}

const styles = StyleSheet.create({
  card: {
    backgroundColor: colors.white,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: colors.border,
    overflow: 'hidden',
    ...shadows.card,
  },
  header: {
    minHeight: layout.cardHeaderHeight,
    borderBottomWidth: 1,
    borderBottomColor: colors.border,
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.sm,
    paddingHorizontal: 20,
  },
  title: { color: colors.navy900, fontSize: 15, fontFamily: fontFamily(600), fontWeight: '600', flexShrink: 1 },
  tag: {
    backgroundColor: colors.gray100,
    borderRadius: radius.pill,
    paddingHorizontal: 8,
    paddingVertical: 2,
  },
  tagText: { color: colors.label, fontSize: 12, fontFamily: fontFamily(600), fontWeight: '600' },
  spacer: { flex: 1 },
  body: {
    paddingVertical: layout.cardPaddingY,
    paddingHorizontal: layout.cardPaddingX,
    gap: spacing.md,
  },
});
