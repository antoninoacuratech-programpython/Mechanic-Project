import { useState } from 'react';
import { Pressable, StyleSheet, View } from 'react-native';
import { Text } from 'react-native-paper';

import { SectionCard } from '@/components/SectionCard';
import { fontFamily } from '@/theme/fonts';
import { chartColors, colors, radius, shadows, spacing } from '@/theme/tokens';
import type { PanelChart } from '@/types/api';
import { axisTicks, compactValue } from '@/utils/chartScale';
import { formatKz } from '@/utils/format';

const PLOT_HEIGHT = 200;
const TOOLTIP_WIDTH = 190;
const LINE = 2;
const DOT = 10;
const VALUE_WIDTH = 64;

/** Cor por série. Aprovados/rejeitados em azul/vermelho: verde/vermelho confunde-se no daltonismo. */
const SERIES_COLOR: Record<string, string> = {
  amount: chartColors.green,
  completed: chartColors.green,
  received: chartColors.blue,
  deliveries: chartColors.green,
  orders: chartColors.blue,
  approved: chartColors.blue,
  rejected: chartColors.red,
};

const ICON: Record<string, string> = {
  delivered_total_by_month: 'cash-multiple',
  deliveries_by_month: 'car-multiple',
  quotes_by_month: 'file-check-outline',
  orders_by_status: 'wrench-clock',
  services_by_month: 'chart-column',
  completed_by_month: 'check-decagram-outline',
};

const colorOf = (key: string) => SERIES_COLOR[key] ?? chartColors.gray;

const fullValue = (chart: PanelChart, value: number) => (chart.kind === 'money' ? formatKz(value) : String(value));

function describe(chart: PanelChart, index: number): string {
  const point = chart.points[index];
  return `${point.label}: ${chart.series.map((s, i) => `${s.label} ${fullValue(chart, point.values[i] ?? 0)}`).join(' · ')}`;
}

function Legend({ chart, line }: { chart: PanelChart; line: boolean }) {
  return (
    <View style={styles.legend}>
      {chart.series.map((s) => (
        <View key={s.key} style={styles.legendItem}>
          <View style={[line ? styles.swatchLine : styles.swatch, { backgroundColor: colorOf(s.key) }]} />
          <Text style={styles.legendText}>{s.label}</Text>
        </View>
      ))}
    </View>
  );
}

function Tooltip({ chart, index, width }: { chart: PanelChart; index: number; width: number }) {
  const point = chart.points[index];
  const slot = width / chart.points.length;
  // Ao lado do mês apontado, para não tapar as colunas; na segunda metade passa para a esquerda.
  const beside = index < chart.points.length / 2 ? (index + 1) * slot : index * slot - TOOLTIP_WIDTH;
  return (
    <View style={[styles.tooltip, { left: Math.max(0, Math.min(beside, width - TOOLTIP_WIDTH)) }]}>
      <Text style={styles.tooltipTitle}>{point.label}</Text>
      {chart.series.map((s, i) => (
        <View key={s.key} style={styles.legendItem}>
          <View style={[styles.swatch, { backgroundColor: colorOf(s.key) }]} />
          <Text style={styles.tooltipText}>
            {s.label}: <Text style={styles.tooltipValue}>{fullValue(chart, point.values[i] ?? 0)}</Text>
          </Text>
        </View>
      ))}
    </View>
  );
}

/** Linha de cada série, ligando o centro de cada mês; os troços são vistas rodadas. */
function Lines({ chart, top, width }: { chart: PanelChart; top: number; width: number }) {
  const slot = width / chart.points.length;
  return (
    <View style={styles.overlay}>
      {chart.series.map((s, i) => {
        const dots = chart.points.map((p, index) => {
          const value = p.values[i] ?? 0;
          return { value, x: (index + 0.5) * slot, y: PLOT_HEIGHT * (1 - value / top) };
        });
        const color = colorOf(s.key);
        const peak = Math.max(...dots.map((dot) => dot.value));
        // Sem largura para todos os números, ficam o máximo e o mês actual; os outros vêem-se ao tocar.
        const labelled = dots.filter((dot, index) => dot.value > 0 && (slot >= 62 || dot.value === peak || index === dots.length - 1));
        return (
          <View key={s.key} style={styles.overlay}>
            {dots.slice(1).map((to, index) => {
              const from = dots[index];
              const length = Math.hypot(to.x - from.x, to.y - from.y);
              return (
                <View
                  key={to.x}
                  style={{
                    position: 'absolute',
                    left: (from.x + to.x - length) / 2,
                    top: (from.y + to.y - LINE) / 2,
                    width: length,
                    height: LINE,
                    backgroundColor: color,
                    transform: [{ rotate: `${Math.atan2(to.y - from.y, to.x - from.x)}rad` }],
                  }}
                />
              );
            })}
            {dots.map((dot) => (
              <View key={dot.x} style={[styles.dot, { left: dot.x - DOT / 2, top: dot.y - DOT / 2, backgroundColor: color }]} />
            ))}
            {chart.series.length === 1
              ? labelled.map((dot) => {
                  const index = dots.indexOf(dot);
                  const higher = (other?: { value: number }) => !other || other.value > dot.value;
                  // Num vale, o número passa para baixo do ponto para a linha não o atravessar.
                  const below = higher(dots[index - 1]) && higher(dots[index + 1]) && dot.y < PLOT_HEIGHT - 28;
                  return (
                    <Text key={dot.x} numberOfLines={1} style={[styles.value, styles.dotValue, { left: dot.x - VALUE_WIDTH / 2, top: below ? dot.y + 8 : dot.y - 26 }]}>
                      {compactValue(dot.value)}
                    </Text>
                  );
                })
              : null}
          </View>
        );
      })}
    </View>
  );
}

/** Evolução mensal: colunas agrupadas, ou linha quando a medida é dinheiro. */
function MonthPlot({ chart, line, max }: { chart: PanelChart; line: boolean; max: number }) {
  const [active, setActive] = useState<number | null>(null);
  const [width, setWidth] = useState(0);
  const ticks = axisTicks(max, chart.kind === 'count');
  const top = ticks[ticks.length - 1];
  const slot = width / chart.points.length;
  const columnWidth = Math.max(8, Math.min(44, (slot * 0.72) / chart.series.length));
  const shown = active !== null && active < chart.points.length ? active : null;

  return (
    <View style={styles.month}>
      <View style={[styles.yAxis, chart.kind === 'money' && styles.yAxisMoney]}>
        {ticks.map((tick) => (
          <Text key={tick} numberOfLines={1} style={[styles.axis, styles.yTick, { bottom: (tick / top) * PLOT_HEIGHT - 9 }]}>
            {compactValue(tick)}
          </Text>
        ))}
      </View>
      <View style={styles.plotColumn}>
        <View style={styles.plot} onLayout={(event) => setWidth(event.nativeEvent.layout.width)}>
          {ticks.map((tick) => (
            <View key={tick} style={[styles.grid, tick === 0 && styles.baseline, { bottom: (tick / top) * PLOT_HEIGHT }]} />
          ))}
          <View style={styles.slots}>
            {chart.points.map((point, index) => (
              <Pressable
                key={point.key}
                style={[styles.slot, shown === index && styles.activeSlot]}
                accessibilityLabel={describe(chart, index)}
                onHoverIn={() => setActive(index)}
                onHoverOut={() => setActive(null)}
                onFocus={() => setActive(index)}
                onBlur={() => setActive(null)}
                onPress={() => setActive(index)}
              >
                {line
                  ? null
                  : chart.series.map((s, i) => {
                      const value = point.values[i] ?? 0;
                      const height = value > 0 ? Math.max(3, (value / top) * PLOT_HEIGHT) : 0;
                      return (
                        <View key={s.key} style={[styles.column, { width: columnWidth, height, backgroundColor: colorOf(s.key) }]}>
                          {chart.series.length === 1 && value > 0 ? <Text style={[styles.value, styles.columnValue]}>{compactValue(value)}</Text> : null}
                        </View>
                      );
                    })}
              </Pressable>
            ))}
          </View>
          {line && width > 0 ? <Lines chart={chart} top={top} width={width} /> : null}
          {shown !== null && width > 0 ? <Tooltip chart={chart} index={shown} width={width} /> : null}
        </View>
        <View style={styles.xAxis}>
          {chart.points.map((point) => {
            const [month, year] = point.label.split(' ');
            return (
              <Text key={point.key} numberOfLines={1} style={[styles.axis, styles.xTick]}>
                {slot >= 62 ? `${month.slice(0, 3)}. ${year}` : month.slice(0, 3)}
              </Text>
            );
          })}
        </View>
      </View>
    </View>
  );
}

/** Uma medida por categoria: barras horizontais, porque os nomes dos estados são longos. */
function Bars({ chart, max }: { chart: PanelChart; max: number }) {
  const ticks = axisTicks(max, chart.kind === 'count');
  const top = ticks[ticks.length - 1];
  return (
    <View style={styles.bars}>
      <View style={styles.barRows}>
        <View style={styles.barGrid}>
          {ticks.map((tick) => (
            <View key={tick} style={[styles.barGridLine, tick === 0 && styles.barBaseline, { left: `${(tick / top) * 100}%` }]} />
          ))}
        </View>
        {chart.points.map((point, index) => (
          <View key={point.key} style={styles.barRow} accessible accessibilityLabel={describe(chart, index)}>
            <Text style={styles.barLabel}>{point.label}</Text>
            <View style={styles.barTrack}>
              <View style={[styles.barFill, { width: `${(point.values[0] / top) * 100}%`, backgroundColor: colorOf(chart.series[0].key) }]} />
              <Text style={[styles.value, styles.barValue]}>{compactValue(point.values[0])}</Text>
            </View>
          </View>
        ))}
      </View>
      <View style={styles.barAxis}>
        {ticks.map((tick) => (
          <Text key={tick} style={[styles.axis, styles.barTick, { left: `${(tick / top) * 100}%` }]}>
            {compactValue(tick)}
          </Text>
        ))}
      </View>
    </View>
  );
}

/** Gráfico de um painel, com legenda, eixo de valores e detalhe ao apontar ou tocar. */
export function ChartCard({ chart }: { chart: PanelChart }) {
  const max = Math.max(0, ...chart.points.flatMap((p) => p.values));
  const monthly = chart.type === 'columns';
  const line = monthly && chart.kind === 'money';
  return (
    <SectionCard title={chart.title} icon={ICON[chart.key] ?? 'chart-box-outline'} style={styles.card}>
      {max === 0 ? (
        <Text style={styles.empty}>{monthly ? 'Sem registos nos últimos seis meses.' : 'Nenhum serviço na oficina.'}</Text>
      ) : (
        <>
          <Legend chart={chart} line={line} />
          {monthly ? <MonthPlot chart={chart} line={line} max={max} /> : <Bars chart={chart} max={max} />}
        </>
      )}
    </SectionCard>
  );
}

const BAR_LABEL = 130;
/** Espaço à direita para o número da barra mais comprida. */
const BAR_END = 36;

const styles = StyleSheet.create({
  card: { flexGrow: 1, flexShrink: 1, flexBasis: 420, minWidth: 0 },
  empty: { color: colors.textMuted, textAlign: 'center', paddingVertical: spacing.xxl },
  legend: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.lg },
  legendItem: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm },
  legendText: { fontSize: 13, color: colors.text },
  swatch: { width: 12, height: 12, borderRadius: 3 },
  swatchLine: { width: 20, height: 3, borderRadius: 2 },
  axis: { fontSize: 12, lineHeight: 18, color: colors.textMuted, fontVariant: ['tabular-nums'] },
  value: { fontSize: 12, lineHeight: 18, color: chartColors.dark, fontFamily: fontFamily(600), fontWeight: '600', textAlign: 'center' },
  // A folga em cima é para o número da coluna mais alta.
  month: { flexDirection: 'row', gap: spacing.sm, paddingTop: 20 },
  yAxis: { width: 28, height: PLOT_HEIGHT },
  yAxisMoney: { width: 52 },
  yTick: { position: 'absolute', right: 0 },
  plotColumn: { flex: 1, minWidth: 0, gap: spacing.sm },
  plot: { height: PLOT_HEIGHT },
  grid: { position: 'absolute', left: 0, right: 0, height: 1, backgroundColor: colors.gray200 },
  baseline: { backgroundColor: colors.borderStrong },
  slots: { flex: 1, flexDirection: 'row' },
  slot: { flex: 1, minWidth: 0, flexDirection: 'row', alignItems: 'flex-end', justifyContent: 'center', gap: 2 },
  activeSlot: { backgroundColor: 'rgba(29,41,53,0.05)' },
  column: { borderTopLeftRadius: 4, borderTopRightRadius: 4 },
  columnValue: { position: 'absolute', top: -20, left: -10, right: -10 },
  overlay: { ...StyleSheet.absoluteFill, pointerEvents: 'none' },
  dot: { position: 'absolute', width: DOT, height: DOT, borderRadius: DOT / 2, borderWidth: 2, borderColor: colors.white },
  dotValue: { position: 'absolute', width: VALUE_WIDTH },
  tooltip: {
    position: 'absolute',
    top: 8,
    width: TOOLTIP_WIDTH,
    padding: spacing.md,
    gap: spacing.xs,
    borderRadius: radius.sm,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.white,
    pointerEvents: 'none',
    ...shadows.pop,
  },
  tooltipTitle: { fontSize: 13, color: colors.text, fontFamily: fontFamily(600), fontWeight: '600' },
  tooltipText: { flex: 1, fontSize: 13, color: colors.label },
  tooltipValue: { fontSize: 13, color: colors.text, fontFamily: fontFamily(600), fontWeight: '600' },
  xAxis: { flexDirection: 'row' },
  xTick: { flex: 1, minWidth: 0, textAlign: 'center' },
  bars: { gap: spacing.xs, paddingTop: spacing.md },
  barRows: { gap: spacing.md, paddingVertical: spacing.sm },
  barGrid: { position: 'absolute', top: 0, bottom: 0, left: BAR_LABEL, right: BAR_END },
  barGridLine: { position: 'absolute', top: 0, bottom: 0, width: 1, backgroundColor: colors.gray200 },
  barBaseline: { backgroundColor: colors.borderStrong },
  barRow: { flexDirection: 'row', alignItems: 'center' },
  barLabel: { width: BAR_LABEL, paddingRight: spacing.md, fontSize: 13, color: colors.text },
  barTrack: { flex: 1, flexDirection: 'row', alignItems: 'center', marginRight: BAR_END },
  barFill: { height: 22, borderTopRightRadius: 4, borderBottomRightRadius: 4 },
  barValue: { marginLeft: spacing.sm, marginRight: -BAR_END },
  barAxis: { height: 18, marginLeft: BAR_LABEL, marginRight: BAR_END },
  barTick: { position: 'absolute', width: 40, marginLeft: -20, textAlign: 'center' },
});
