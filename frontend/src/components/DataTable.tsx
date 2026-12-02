import type { ReactNode } from 'react';
import { Pressable, ScrollView, StyleSheet, View } from 'react-native';
import { Text } from 'react-native-paper';

import { fontFamily } from '@/theme/fonts';
import { colors, spacing } from '@/theme/tokens';

export interface Column<T> {
  key: string;
  title: string;
  /** Proporção da largura (flex). */
  flex?: number;
  minWidth?: number;
  align?: 'left' | 'right';
  render: (row: T) => ReactNode;
}

interface DataTableProps<T> {
  columns: Column<T>[];
  rows: T[];
  rowKey: (row: T) => string;
  onRowPress?: (row: T) => void;
  /** Rodapé "A mostrar X de Y" (§4.4). */
  total?: number;
}

/**
 * Tabela SysMach (GUIA-DE-ESTILO.md §4.4): cabeçalho #F1F1F1 12 px 500,
 * linhas 13 px com padding 12/16 e borda inferior, números à direita.
 * Em ecrãs estreitos faz scroll horizontal em vez de esmagar as colunas.
 */
export function DataTable<T>({ columns, rows, rowKey, onRowPress, total }: DataTableProps<T>) {
  const minWidth = columns.reduce((sum, c) => sum + (c.minWidth ?? 100), 0);
  return (
    <View>
      <ScrollView horizontal contentContainerStyle={styles.scroll}>
        <View style={[styles.table, { minWidth }]}>
          <View style={[styles.row, styles.head]}>
            {columns.map((c) => (
              <Text
                key={c.key}
                style={[
                  styles.headText,
                  { flex: c.flex ?? 1, minWidth: c.minWidth ?? 100 },
                  c.align === 'right' && styles.right,
                ]}
              >
                {c.title}
              </Text>
            ))}
          </View>
          {rows.map((row) => {
            const cells = columns.map((c) => (
              <View
                key={c.key}
                style={[
                  styles.cell,
                  { flex: c.flex ?? 1, minWidth: c.minWidth ?? 100 },
                  c.align === 'right' && styles.cellRight,
                ]}
              >
                {c.render(row)}
              </View>
            ));
            return onRowPress ? (
              <Pressable
                key={rowKey(row)}
                accessibilityRole="button"
                onPress={() => onRowPress(row)}
                style={(state) => [
                  styles.row,
                  styles.body,
                  // `hovered` só existe na Web (react-native-web).
                  (state as { hovered?: boolean }).hovered && styles.hover,
                ]}
              >
                {cells}
              </Pressable>
            ) : (
              <View key={rowKey(row)} style={[styles.row, styles.body]}>
                {cells}
              </View>
            );
          })}
        </View>
      </ScrollView>
      {total !== undefined ? (
        <Text style={styles.footer}>
          A mostrar {rows.length === 0 ? 0 : 1}–{rows.length} de {total}
        </Text>
      ) : null}
    </View>
  );
}

/** Texto de célula (13 px) com sub-texto opcional (11 px cinza). */
export function Cell({ children, sub, strong, id }: { children: ReactNode; sub?: ReactNode; strong?: boolean; id?: boolean }) {
  return (
    <View style={styles.cellTexts}>
      <Text style={[styles.cellText, strong && styles.strong, id && styles.id]} numberOfLines={2}>
        {children}
      </Text>
      {sub ? (typeof sub === 'string' ? <Text style={styles.sub}>{sub}</Text> : sub) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  scroll: { flexGrow: 1 },
  table: { flex: 1 },
  row: { flexDirection: 'row', alignItems: 'center' },
  head: { backgroundColor: colors.gray100, paddingVertical: 13, paddingHorizontal: spacing.sm },
  headText: {
    paddingHorizontal: spacing.sm,
    fontSize: 12,
    color: colors.label,
    fontFamily: fontFamily(500),
    fontWeight: '500',
  },
  body: {
    minHeight: 52,
    paddingVertical: spacing.md,
    paddingHorizontal: spacing.sm,
    borderBottomWidth: 1,
    borderBottomColor: colors.border,
    backgroundColor: colors.white,
  },
  hover: { backgroundColor: '#FAFAFA' },
  cell: { paddingHorizontal: spacing.sm, justifyContent: 'center' },
  cellRight: { alignItems: 'flex-end' },
  right: { textAlign: 'right' },
  cellTexts: { gap: 3 },
  cellText: { fontSize: 13, lineHeight: 19, color: colors.text, fontVariant: ['tabular-nums'] },
  strong: { fontFamily: fontFamily(600), fontWeight: '600', color: colors.ink },
  id: { fontFamily: fontFamily(600), fontWeight: '600', color: colors.navy },
  sub: { fontSize: 11, color: colors.textMuted },
  footer: { fontSize: 12, color: colors.textMuted, paddingHorizontal: spacing.lg, paddingVertical: spacing.md },
});
