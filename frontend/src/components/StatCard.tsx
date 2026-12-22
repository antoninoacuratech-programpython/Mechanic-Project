import { Pressable, type StyleProp, StyleSheet, View, type ViewStyle } from 'react-native';
import { Icon, Text } from 'react-native-paper';

import { fontFamily } from '@/theme/fonts';
import { colors, radius, shadows, spacing, statusColors } from '@/theme/tokens';
import type { PanelStat, StatTone } from '@/types/api';
import { formatKz } from '@/utils/format';

const TONE: Record<StatTone, { background: string; text: string }> = {
  success: statusColors.success,
  danger: statusColors.danger,
  info: statusColors.info,
  warning: statusColors.warning,
  neutral: { background: colors.gray100, text: colors.label },
};

/** Ícone por indicador; os desconhecidos usam um gráfico genérico. */
const ICON: Record<string, string> = {
  delivered_today_total: 'cash-plus',
  delivered_month_total: 'cash-multiple',
  quotes_pending: 'file-clock-outline',
  quotes_approved: 'file-check-outline',
  quotes_rejected: 'file-cancel-outline',
  orders_pending: 'wrench-clock',
  orders_ready: 'car-wrench',
  orders_completed_month: 'check-decagram-outline',
  deliveries_today: 'car-arrow-right',
  deliveries_month: 'car-multiple',
  parts_total: 'package-variant-closed',
  low_stock: 'package-variant-remove',
  customers_total: 'account-group-outline',
  mechanics_total: 'account-wrench-outline',
  tasks_open: 'clipboard-list-outline',
  services_today: 'clipboard-plus-outline',
};

/** Cartão de indicador: rótulo e ícone em cima, valor em destaque por baixo. */
export function StatCard({ stat, style, onPress }: { stat: PanelStat; style?: StyleProp<ViewStyle>; onPress?: () => void }) {
  const tone = TONE[stat.tone] ?? TONE.neutral;
  const value = stat.kind === 'money' ? formatKz(stat.value) : String(stat.value);
  const label = `${stat.label}: ${value}${stat.hint ? `, ${stat.hint}` : ''}`;
  const content = (
    <>
      <View style={styles.top}>
        <Text style={styles.label}>{stat.label}</Text>
        <View style={[styles.icon, { backgroundColor: tone.background }]}>
          <Icon source={ICON[stat.key] ?? 'chart-box-outline'} size={16} color={tone.text} />
        </View>
      </View>
      <View>
        <Text style={[styles.value, stat.kind === 'money' && styles.money]}>{value}</Text>
        {stat.hint ? <Text style={styles.hint}>{stat.hint}</Text> : null}
      </View>
    </>
  );
  return onPress ? (
    <Pressable
      accessibilityRole="link"
      accessibilityLabel={label}
      onPress={onPress}
      // `hovered` só existe na Web (react-native-web).
      style={(state) => [styles.card, (state.pressed || (state as { hovered?: boolean }).hovered) && styles.hover, style]}
    >
      {content}
    </Pressable>
  ) : (
    <View style={[styles.card, style]} accessible accessibilityLabel={label}>
      {content}
    </View>
  );
}

const styles = StyleSheet.create({
  card: {
    backgroundColor: colors.white,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: colors.border,
    padding: spacing.lg,
    gap: spacing.sm,
    ...shadows.card,
  },
  hover: { borderColor: colors.borderStrong, ...shadows.hover },
  top: { flexDirection: 'row', alignItems: 'flex-start', gap: spacing.sm },
  label: { flex: 1, fontSize: 13, lineHeight: 18, color: colors.textMuted, fontFamily: fontFamily(500), fontWeight: '500' },
  icon: { width: 32, height: 32, borderRadius: radius.sm, alignItems: 'center', justifyContent: 'center' },
  value: { fontSize: 28, lineHeight: 36, letterSpacing: -0.5, color: colors.navy900, fontFamily: fontFamily(600), fontWeight: '600', fontVariant: ['tabular-nums'] },
  money: { fontSize: 22 },
  hint: { fontSize: 12, lineHeight: 18, color: colors.textMuted },
});
