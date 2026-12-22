import { createContext, type ReactNode, useContext, useId, useState } from 'react';
import { Pressable, ScrollView, StyleSheet, useWindowDimensions, View } from 'react-native';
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
  /** A célula tem botões ou interruptores próprios: não abre a linha. */
  interactive?: boolean;
  render: (row: T) => ReactNode;
}

interface DataTableProps<T> {
  columns: Column<T>[];
  rows: T[];
  rowKey: (row: T) => string;
  onRowPress?: (row: T) => void;
  /** Rodapé "A mostrar X de Y". */
  total?: number;
}

/** Abaixo desta largura cada linha passa a ficha (rótulo à esquerda, valor à direita). */
const STACK_WIDTH = 600;

/** Alinha à direita o texto das células numéricas e das fichas. */
const RightAligned = createContext(false);

/**
 * Área clicável por trás das células de uma linha. É irmã das células, e não
 * mãe: um botão não pode conter outros botões.
 */
function RowPress({ labelId, onPress }: { labelId: string; onPress: () => void }) {
  return (
    <Pressable
      accessibilityRole="button"
      aria-labelledby={labelId}
      onPress={onPress}
      style={(state) => [
        StyleSheet.absoluteFill,
        // `hovered` só existe na Web (react-native-web).
        (state.pressed || (state as { hovered?: boolean }).hovered) && styles.hover,
      ]}
    />
  );
}

/**
 * Tabela SysMach: cabeçalho cinzento, linhas com borda inferior e números à direita.
 * No telemóvel cada linha passa a ficha; em larguras intermédias desliza na
 * horizontal em vez de esmagar as colunas.
 */
export function DataTable<T>({ columns, rows, rowKey, onRowPress, total }: DataTableProps<T>) {
  const tableId = useId();
  const window = useWindowDimensions();
  const [measured, setMeasured] = useState<number | null>(null);
  const minWidth = columns.reduce((sum, c) => sum + (c.minWidth ?? 100), 0);
  const available = measured ?? window.width;
  const stacked = available < STACK_WIDTH && minWidth > available;
  const last = rows.length - 1;
  return (
    <View onLayout={(event) => setMeasured(event.nativeEvent.layout.width)}>
      {stacked ? (
        rows.map((row, index) => {
          const labelId = `${tableId}-${rowKey(row)}`;
          return (
            <View key={rowKey(row)} style={[styles.stacked, index === last && total === undefined && styles.lastRow]}>
              {onRowPress ? <RowPress labelId={labelId} onPress={() => onRowPress(row)} /> : null}
              {columns.map((c, position) => {
                const through = onRowPress && !c.interactive && styles.through;
                return position === 0 ? (
                  <View key={c.key} id={labelId} style={through}>
                    {c.render(row)}
                  </View>
                ) : (
                  <View key={c.key} style={[styles.pair, through]}>
                    {c.title ? <Text style={styles.pairLabel}>{c.title}</Text> : null}
                    <View style={styles.pairValue}>
                      <RightAligned.Provider value>
                        <View style={styles.shrink}>{c.render(row)}</View>
                      </RightAligned.Provider>
                    </View>
                  </View>
                );
              })}
            </View>
          );
        })
      ) : (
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
            {rows.map((row, index) => {
              const edge = index === last && total === undefined && styles.lastRow;
              const labelId = `${tableId}-${rowKey(row)}`;
              return (
                <View key={rowKey(row)} style={[styles.row, styles.body, edge]}>
                  {onRowPress ? <RowPress labelId={labelId} onPress={() => onRowPress(row)} /> : null}
                  {columns.map((c, position) => (
                    <View
                      key={c.key}
                      id={position === 0 ? labelId : undefined}
                      style={[
                        styles.cell,
                        { flex: c.flex ?? 1, minWidth: c.minWidth ?? 100 },
                        c.align === 'right' && styles.cellRight,
                        onRowPress && !c.interactive && styles.through,
                      ]}
                    >
                      {c.align === 'right' ? (
                        <RightAligned.Provider value>
                          <View style={styles.shrink}>{c.render(row)}</View>
                        </RightAligned.Provider>
                      ) : (
                        c.render(row)
                      )}
                    </View>
                  ))}
                </View>
              );
            })}
          </View>
        </ScrollView>
      )}
      {total !== undefined ? (
        <Text style={styles.footer}>
          A mostrar {rows.length === 0 ? 0 : 1}–{rows.length} de {total}
        </Text>
      ) : null}
    </View>
  );
}

/** Texto de célula com sub-texto opcional por baixo. */
export function Cell({ children, sub, strong, id }: { children: ReactNode; sub?: ReactNode; strong?: boolean; id?: boolean }) {
  const right = useContext(RightAligned);
  return (
    <View style={styles.cellTexts}>
      <Text style={[styles.cellText, strong && styles.strong, id && styles.id, right && styles.right]} numberOfLines={2}>
        {children}
      </Text>
      {sub ? (typeof sub === 'string' ? <Text style={[styles.sub, right && styles.right]}>{sub}</Text> : sub) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  scroll: { flexGrow: 1 },
  table: { flex: 1 },
  row: { flexDirection: 'row', alignItems: 'center' },
  head: { backgroundColor: colors.gray100, paddingVertical: 11, paddingHorizontal: spacing.sm },
  headText: {
    paddingHorizontal: spacing.md,
    fontSize: 12,
    color: colors.label,
    fontFamily: fontFamily(500),
    fontWeight: '500',
  },
  body: {
    minHeight: 56,
    paddingVertical: spacing.md,
    paddingHorizontal: spacing.sm,
    borderBottomWidth: 1,
    borderBottomColor: colors.border,
    backgroundColor: colors.white,
  },
  hover: { backgroundColor: colors.hover },
  cell: { paddingHorizontal: spacing.md, justifyContent: 'center' },
  cellRight: { alignItems: 'flex-end' },
  // A etiqueta de estado alinha-se à esquerda por si; a caixa encolhida leva-a para a direita.
  shrink: { maxWidth: '100%' },
  right: { textAlign: 'right' },
  cellTexts: { gap: 2 },
  cellText: { fontSize: 14, lineHeight: 20, color: colors.text, fontVariant: ['tabular-nums'] },
  strong: { fontFamily: fontFamily(600), fontWeight: '600', color: colors.ink },
  id: { fontFamily: fontFamily(600), fontWeight: '600', color: colors.navy },
  sub: { fontSize: 12, lineHeight: 17, color: colors.textMuted },
  footer: { fontSize: 12, color: colors.textMuted, paddingHorizontal: 20, paddingVertical: spacing.md },
  // O clique atravessa a célula e chega à área clicável da linha.
  through: { pointerEvents: 'none' },
  lastRow: { borderBottomWidth: 0 },
  stacked: { padding: spacing.lg, gap: spacing.sm, borderBottomWidth: 1, borderBottomColor: colors.border },
  pair: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: spacing.lg, minHeight: 24 },
  pairLabel: { fontSize: 13, color: colors.textMuted },
  pairValue: { flex: 1, alignItems: 'flex-end' },
});
