import { StyleSheet, View } from 'react-native';
import { Card, Icon, Text } from 'react-native-paper';

import { chartColors, colors, spacing } from '@/theme/tokens';
import type { PanelStat, StatTone } from '@/types/api';
import { formatKz } from '@/utils/format';

const TONE: Record<StatTone, string> = {
  success: chartColors.green,
  danger: chartColors.red,
  info: chartColors.blue,
  warning: chartColors.amber,
  neutral: chartColors.gray,
};

/** Indicadores com cor própria, para se distinguirem dos restantes do mesmo tom. */
const ACCENT: Record<string, string> = {
  deliveries_today: chartColors.cyan,
  deliveries_month: chartColors.cyan,
  customers_total: chartColors.purple,
  mechanics_total: chartColors.purple,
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

/** Cartão de indicador do painel: ícone colorido, valor e rótulo. */
export function StatCard({ stat }: { stat: PanelStat }) {
  const accent = ACCENT[stat.key] ?? TONE[stat.tone] ?? TONE.neutral;
  const value = stat.kind === 'money' ? formatKz(stat.value) : String(stat.value);
  return (
    <Card mode="outlined" style={styles.card} accessibilityLabel={`${stat.label}: ${value}`}>
      <Card.Content style={styles.content}>
        <View style={[styles.icon, { backgroundColor: accent }]}>
          <Icon source={ICON[stat.key] ?? 'chart-box-outline'} size={26} color={accent === chartColors.amber ? chartColors.dark : colors.white} />
        </View>
        <View style={styles.texts}>
          <Text variant="headlineSmall" style={styles.value} numberOfLines={1}>
            {value}
          </Text>
          <Text variant="bodyMedium">{stat.label}</Text>
          {stat.hint ? (
            <Text variant="bodySmall" style={styles.hint}>
              {stat.hint}
            </Text>
          ) : null}
        </View>
      </Card.Content>
    </Card>
  );
}

const styles = StyleSheet.create({
  card: { flexGrow: 1, flexBasis: 240 },
  content: { flexDirection: 'row', alignItems: 'flex-start', gap: spacing.md },
  icon: { width: 52, height: 52, borderRadius: 12, alignItems: 'center', justifyContent: 'center' },
  texts: { flex: 1, gap: 2 },
  value: { fontWeight: '700', color: chartColors.dark },
  hint: { color: colors.textMuted },
});
