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
  /** Tag pill laranja depois do título ("Hoje", "128"). */
  tag?: string | number;
  /** Acções à direita do cabeçalho (ex.: botão compacto). */
  right?: ReactNode;
  children: ReactNode;
  /** Sem padding no corpo (tabelas encostadas às margens). */
  flush?: boolean;
  style?: StyleProp<ViewStyle>;
}

/**
 * Card-assinatura SysMach (GUIA-DE-ESTILO.md §4.1): corpo branco, raio 6,
 * sombra de card e cabeçalho grafite de 48 px com título branco 14 px.
 */
export function SectionCard({ title, icon, tag, right, children, flush, style }: SectionCardProps) {
  return (
    <View style={[styles.card, style]}>
      <View style={styles.header}>
        {icon ? <AppIcon name={icon} size={16} color={colors.orange500} /> : null}
        <Text style={styles.title} numberOfLines={1}>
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
    overflow: 'hidden',
    ...shadows.card,
  },
  header: {
    minHeight: layout.cardHeaderHeight,
    backgroundColor: colors.navy900,
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.sm,
    paddingHorizontal: 20,
  },
  title: { color: colors.white, fontSize: 14, fontFamily: fontFamily(400), flexShrink: 1 },
  tag: {
    backgroundColor: colors.orange500,
    borderRadius: radius.pill,
    paddingHorizontal: 8,
    paddingVertical: 1,
  },
  tagText: { color: colors.white, fontSize: 10, fontFamily: fontFamily(600), fontWeight: '600' },
  spacer: { flex: 1 },
  body: {
    paddingVertical: layout.cardPaddingY,
    paddingHorizontal: layout.cardPaddingX,
    gap: spacing.md,
  },
});
