import { useState } from 'react';
import { Pressable, StyleSheet, View } from 'react-native';
import { Text } from 'react-native-paper';

import { SectionCard } from '@/components/SectionCard';
import { chartColors, colors, spacing } from '@/theme/tokens';
import type { PanelChart } from '@/types/api';
import { formatKz } from '@/utils/format';

const PLOT_HEIGHT = 160;

/** Cor por série. Aprovados/rejeitados em azul/vermelho: verde/vermelho confunde-se no daltonismo. */
const SERIES_COLOR: Record<string, string> = {
  amount: chartColors.green,
  completed: chartColors.green,
  deliveries: chartColors.cyan,
  orders: chartColors.blue,
  approved: chartColors.blue,
  rejected: chartColors.red,
};

const ICON: Record<string, string> = {
  delivered_total_by_month: 'cash-multiple',
  deliveries_by_month: 'car-multiple',
  quotes_by_month: 'file-check-outline',
  orders_by_status: 'wrench-clock',
  completed_by_month: 'check-decagram-outline',
};

const colorOf = (key: string) => SERIES_COLOR[key] ?? chartColors.gray;

/** 1 250 000 → "1,3 M"; o valor completo aparece ao passar o rato ou tocar. */
export function compactValue(value: number): string {
  const short = (n: number, unit: string) => `${n.toFixed(n < 10 ? 1 : 0).replace(/\.0$/, '').replace('.', ',')} ${unit}`;
  if (value >= 999_500) return short(value / 1_000_000, 'M');
  if (value >= 1_000) return short(value / 1_000, 'mil');
  return String(Math.round(value));
}

function describe(chart: PanelChart, index: number): string {
  const point = chart.points[index];
  const values = chart.series.map((s, i) => {
    const value = point.values[i] ?? 0;
    return `${s.label} ${chart.kind === 'money' ? formatKz(value) : value}`;
  });
  return `${point.label}: ${values.join(' · ')}`;
}

interface PlotProps {
  chart: PanelChart;
  max: number;
  active: number | null;
  onActive: (index: number | null) => void;
}

function Columns({ chart, max, active, onActive }: PlotProps) {
  const width = chart.series.length > 1 ? 16 : 24;
  return (
    <View style={styles.columns}>
      {chart.points.map((point, index) => (
        <Pressable
          key={point.key}
          style={styles.slot}
          accessibilityLabel={describe(chart, index)}
          onHoverIn={() => onActive(index)}
          onHoverOut={() => onActive(null)}
          onFocus={() => onActive(index)}
          onBlur={() => onActive(null)}
          onPress={() => onActive(index)}
        >
          <View style={[styles.plot, active === index && styles.activeSlot]}>
            {chart.series.map((s, i) => {
              const value = point.values[i] ?? 0;
              return (
                <View key={s.key} style={[styles.column, { minWidth: width }]}>
                  {value > 0 ? (
                    <Text style={styles.value} numberOfLines={1}>
                      {chart.kind === 'money' ? compactValue(value) : value}
                    </Text>
                  ) : null}
                  <View style={[styles.columnFill, { width, height: value > 0 ? Math.max(3, (value / max) * (PLOT_HEIGHT - 24)) : 0, backgroundColor: colorOf(s.key) }]} />
                </View>
              );
            })}
          </View>
          <Text style={styles.axis}>{point.label.slice(0, 3)}</Text>
        </Pressable>
      ))}
    </View>
  );
}

function Bars({ chart, max }: { chart: PanelChart; max: number }) {
  return (
    <View style={styles.bars}>
      {chart.points.map((point, index) => (
        <View key={point.key} style={styles.barRow} accessible accessibilityLabel={describe(chart, index)}>
          <Text style={styles.barLabel}>{point.label}</Text>
          <View style={styles.barTrack}>
            <View style={{ flexGrow: point.values[0], flexBasis: 0 }}>
              <View style={[styles.barFill, { backgroundColor: colorOf(chart.series[0].key) }]} />
            </View>
            <Text style={styles.value}>{point.values[0]}</Text>
            <View style={{ flexGrow: max - point.values[0], flexBasis: 0 }} />
          </View>
        </View>
      ))}
    </View>
  );
}

/** Gráfico de um painel: colunas por mês ou barras por categoria. */
export function ChartCard({ chart }: { chart: PanelChart }) {
  const [active, setActive] = useState<number | null>(null);
  const max = Math.max(0, ...chart.points.flatMap((p) => p.values));
  const columns = chart.type === 'columns';
  const shown = active !== null && active < chart.points.length ? active : null;

  return (
    <SectionCard title={chart.title} icon={ICON[chart.key] ?? 'chart-box-outline'} style={styles.card}>
      {max === 0 ? (
        <Text style={styles.empty}>{columns ? 'Sem registos nos últimos seis meses.' : 'Nenhum serviço na oficina.'}</Text>
      ) : (
        <>
          {chart.series.length > 1 ? (
            <View style={styles.legend}>
              {chart.series.map((s) => (
                <View key={s.key} style={styles.legendItem}>
                  <View style={[styles.swatch, { backgroundColor: colorOf(s.key) }]} />
                  <Text style={styles.axis}>{s.label}</Text>
                </View>
              ))}
            </View>
          ) : null}
          {columns ? <Columns chart={chart} max={max} active={shown} onActive={setActive} /> : <Bars chart={chart} max={max} />}
          {columns ? <Text style={styles.readout}>{describe(chart, shown ?? chart.points.length - 1)}</Text> : null}
        </>
      )}
    </SectionCard>
  );
}

const styles = StyleSheet.create({
  card: { flexGrow: 1, flexShrink: 1, flexBasis: 420, minWidth: 0 },
  empty: { color: colors.textMuted, textAlign: 'center', paddingVertical: spacing.xxl },
  legend: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.lg },
  legendItem: { flexDirection: 'row', alignItems: 'center', gap: spacing.xs },
  swatch: { width: 10, height: 10, borderRadius: 2 },
  columns: { flexDirection: 'row' },
  slot: { flex: 1, minWidth: 0, gap: spacing.xs },
  plot: {
    height: PLOT_HEIGHT,
    flexDirection: 'row',
    alignItems: 'flex-end',
    justifyContent: 'center',
    gap: 2,
    borderBottomWidth: 1,
    borderBottomColor: colors.borderStrong,
  },
  activeSlot: { backgroundColor: colors.gray100, borderTopLeftRadius: 6, borderTopRightRadius: 6 },
  column: { flexShrink: 1, alignItems: 'center', gap: 2 },
  columnFill: { borderTopLeftRadius: 4, borderTopRightRadius: 4 },
  value: { fontSize: 12, fontWeight: '600', color: chartColors.dark },
  axis: { fontSize: 12, color: colors.textMuted, textAlign: 'center' },
  readout: { fontSize: 12, color: colors.text, textAlign: 'center' },
  bars: { gap: spacing.md },
  barRow: { flexDirection: 'row', alignItems: 'center', gap: spacing.md },
  barLabel: { width: 140, fontSize: 12, color: colors.text },
  barTrack: { flex: 1, flexDirection: 'row', alignItems: 'center', gap: spacing.sm },
  barFill: { height: 20, borderTopRightRadius: 4, borderBottomRightRadius: 4 },
});
