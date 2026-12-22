import { StyleSheet, View } from 'react-native';
import { Text } from 'react-native-paper';

import { colors, spacing } from '@/theme/tokens';
import type { DocumentLine } from '@/types/api';
import { formatKz } from '@/utils/format';

interface Totals {
  subtotal: string;
  discount_total: string;
  tax_total: string;
  total: string;
}

function formatQty(value: string) {
  return Number(value).toLocaleString('pt-PT', { maximumFractionDigits: 2 });
}

/** Linhas e totais tal como calculados pelo servidor. Só leitura. */
export function LinesTable({ lines, totals }: { lines: DocumentLine[]; totals: Totals }) {
  return (
    <View role="table" style={styles.table}>
      <View role="row" style={[styles.row, styles.head]}>
        <Text style={[styles.cell, styles.desc, styles.headText]}>Descrição</Text>
        <Text style={[styles.cell, styles.num, styles.headText]}>Qtd.</Text>
        <Text style={[styles.cell, styles.money, styles.headText]}>Preço</Text>
        <Text style={[styles.cell, styles.money, styles.headText]}>Desconto</Text>
        <Text style={[styles.cell, styles.num, styles.headText]}>IVA</Text>
        <Text style={[styles.cell, styles.money, styles.headText]}>Total</Text>
      </View>
      {lines.length === 0 ? <Text style={styles.empty}>Sem linhas.</Text> : null}
      {lines.map((line) => (
        <View key={line.id} role="row" style={styles.row}>
          <View style={[styles.cell, styles.desc]}>
            <Text>{line.description}</Text>
            <Text style={styles.type}>{line.item_type_label}</Text>
          </View>
          <Text style={[styles.cell, styles.num]}>{formatQty(line.quantity)}</Text>
          <Text style={[styles.cell, styles.money]}>{formatKz(line.unit_price)}</Text>
          <Text style={[styles.cell, styles.money]}>{Number(line.discount) ? `− ${formatKz(line.discount)}` : '—'}</Text>
          <Text style={[styles.cell, styles.num]}>{formatQty(line.tax_rate)} %</Text>
          <Text style={[styles.cell, styles.money, styles.strong]}>{formatKz(line.line_total)}</Text>
        </View>
      ))}
      <View style={styles.totals}>
        <TotalRow label="Subtotal (sem IVA)" value={totals.subtotal} />
        {Number(totals.discount_total) ? <TotalRow label="Descontos incluídos" value={totals.discount_total} /> : null}
        <TotalRow label="IVA" value={totals.tax_total} />
        <TotalRow label="Total" value={totals.total} strong />
      </View>
    </View>
  );
}

function TotalRow({ label, value, strong }: { label: string; value: string; strong?: boolean }) {
  return (
    <View style={styles.totalRow}>
      <Text style={[styles.totalLabel, strong && styles.strong]}>{label}</Text>
      <Text style={[styles.totalValue, strong && styles.grandTotal]}>{formatKz(value)}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  table: { gap: 0 },
  row: { flexDirection: 'row', alignItems: 'center', paddingVertical: spacing.sm, borderBottomWidth: 1, borderBottomColor: colors.border, gap: spacing.sm },
  head: { borderBottomColor: colors.navy900, paddingTop: 0 },
  headText: { color: colors.textMuted, fontSize: 12, fontWeight: '600', textTransform: 'uppercase' },
  cell: { flexShrink: 1 },
  desc: { flex: 3, minWidth: 140 },
  num: { flex: 1, textAlign: 'right', minWidth: 44, fontVariant: ['tabular-nums'] },
  money: { flex: 1.6, textAlign: 'right', minWidth: 90, fontVariant: ['tabular-nums'] },
  type: { color: colors.textMuted, fontSize: 12 },
  strong: { fontWeight: '700', color: colors.navy900 },
  empty: { color: colors.textMuted, paddingVertical: spacing.md },
  totals: { alignSelf: 'flex-end', minWidth: 260, paddingTop: spacing.md, gap: spacing.xs },
  totalRow: { flexDirection: 'row', justifyContent: 'space-between', gap: spacing.xl },
  totalLabel: { color: colors.textMuted },
  totalValue: { fontVariant: ['tabular-nums'] },
  grandTotal: { fontWeight: '700', fontSize: 18, color: colors.navy900 },
});
