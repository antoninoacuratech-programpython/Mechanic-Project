import { useLocalSearchParams } from 'expo-router';
import { useEffect, useState } from 'react';
import { StyleSheet, TextInput as NativeInput, View } from 'react-native';
import { Text } from 'react-native-paper';

import { Searchbar } from '@/components/Searchbar';
import { Button } from '@/components/Button';
import { ConfirmDialog } from '@/components/ConfirmDialog';
import { Cell, DataTable } from '@/components/DataTable';
import { PageHeader } from '@/components/PageHeader';
import { QueryState } from '@/components/QueryState';
import { Screen } from '@/components/Screen';
import { SectionCard } from '@/components/SectionCard';
import { StatusChip } from '@/components/StatusChip';
import { usePermission } from '@/contexts/AuthContext';
import { useFeedback } from '@/contexts/FeedbackContext';
import { fontFamily } from '@/theme/fonts';
import { colors, radius, spacing } from '@/theme/tokens';
import type { StockCountDetail } from '@/types/api';
import { formatDateTime, formatQty } from '@/utils/format';

import { useCloseCount, useCount, useRecordCount } from './queries';
import { toDecimal } from './shared';

function CountBody({ count }: { count: StockCountDetail }) {
  const canAdjust = usePermission('inventory.adjust');
  const { notify, notifyError } = useFeedback();
  const record = useRecordCount(count.id);
  const close = useCloseCount(count.id);
  const editable = canAdjust && count.status === 'ABERTA';
  const [values, setValues] = useState<Record<string, string>>({});
  const [search, setSearch] = useState('');
  const [confirming, setConfirming] = useState(false);

  useEffect(() => {
    const initial: Record<string, string> = {};
    for (const line of count.lines) {
      initial[line.part.id] = line.counted_quantity === null ? '' : String(Number(line.counted_quantity));
    }
    setValues(initial);
  }, [count]);

  // Só as linhas alteradas vão para o servidor.
  const changed = count.lines.filter((line) => {
    const current = line.counted_quantity === null ? '' : String(Number(line.counted_quantity));
    return (values[line.part.id] ?? '') !== current;
  });
  const invalid = changed.some((line) => (values[line.part.id] ?? '').trim() !== '' && toDecimal(values[line.part.id]) === null);
  const counted = count.lines.filter((l) => l.counted_quantity !== null).length;
  const term = search.trim().toLowerCase();
  const rows = term
    ? count.lines.filter((l) => l.part.name.toLowerCase().includes(term) || l.part.sku.toLowerCase().includes(term))
    : count.lines;

  const save = async () => {
    if (changed.length === 0 || invalid) return true;
    try {
      await record.mutateAsync(
        changed.map((line) => {
          const text = (values[line.part.id] ?? '').trim();
          return { part: line.part.id, counted_quantity: text ? toDecimal(text) : null };
        }),
      );
      notify('Quantidades guardadas.');
      return true;
    } catch (err) {
      notifyError(err);
      return false;
    }
  };

  const finish = async () => {
    if (!(await save())) return;
    try {
      await close.mutateAsync();
      notify('Contagem fechada; as diferenças geraram ajustes de estoque.');
      setConfirming(false);
    } catch (err) {
      notifyError(err);
    }
  };

  return (
    <>
      <PageHeader
        title="Contagem de inventário"
        subtitle={`Aberta em ${formatDateTime(count.created_at)}${count.notes ? ` · ${count.notes}` : ''}`}
        actions={
          editable ? (
            <View style={styles.actions}>
              <Button mode="outlined" icon="content-save-outline" disabled={changed.length === 0 || invalid} loading={record.isPending} onPress={() => void save()}>
                Guardar
              </Button>
              <Button mode="contained" icon="check" disabled={invalid} onPress={() => setConfirming(true)}>
                Fechar contagem
              </Button>
            </View>
          ) : null
        }
      />
      <View style={styles.meta}>
        <StatusChip label={count.status_label} tone={count.status === 'ABERTA' ? 'warning' : 'success'} />
        <Text style={styles.muted}>
          {counted} de {count.lines.length} peças contadas
          {count.closed_at ? ` · fechada em ${formatDateTime(count.closed_at)}` : ''}
          {count.notes ? ` · ${count.notes}` : ''}
        </Text>
      </View>
      <Searchbar placeholder="Filtrar por nome ou código" value={search} onChangeText={setSearch} />
      <SectionCard title="Linhas da contagem" icon="clipboard-check" tag={count.lines.length} flush>
        <DataTable
          rows={rows}
          rowKey={(l) => l.part.id}
          columns={[
            { key: 'part', title: 'Peça', flex: 2, minWidth: 220, render: (l) => <Cell strong sub={l.part.sku}>{l.part.name}</Cell> },
            { key: 'expected', title: 'Sistema', align: 'right', minWidth: 100, render: (l) => <Cell>{formatQty(l.expected_quantity, l.part.unit)}</Cell> },
            {
              key: 'counted',
              title: 'Contado',
              align: 'right',
              minWidth: 130,
              render: (l) =>
                editable ? (
                  <NativeInput
                    accessibilityLabel={`Quantidade contada de ${l.part.name}`}
                    value={values[l.part.id] ?? ''}
                    onChangeText={(text) => setValues((v) => ({ ...v, [l.part.id]: text }))}
                    keyboardType="decimal-pad"
                    placeholder="—"
                    placeholderTextColor={colors.placeholder}
                    style={[
                      styles.input,
                      (values[l.part.id] ?? '').trim() !== '' && toDecimal(values[l.part.id]) === null && styles.inputError,
                    ]}
                  />
                ) : (
                  <Cell strong>{formatQty(l.counted_quantity, l.part.unit)}</Cell>
                ),
            },
            {
              key: 'diff',
              title: 'Diferença',
              align: 'right',
              minWidth: 110,
              render: (l) => {
                if (l.difference === null) return <Cell>—</Cell>;
                const diff = Number(l.difference);
                if (diff === 0) return <StatusChip label="0" tone="success" />;
                return <StatusChip label={`${diff > 0 ? '+' : ''}${formatQty(diff, l.part.unit)}`} tone={diff > 0 ? 'info' : 'danger'} />;
              },
            },
          ]}
        />
      </SectionCard>
      <ConfirmDialog
        visible={confirming}
        title="Fechar contagem"
        message="As alterações por guardar são gravadas e o estoque das peças contadas passa a ser igual ao contado; as não contadas ficam como estão. Uma contagem fechada não se reabre."
        confirmLabel="Fechar e ajustar"
        loading={record.isPending || close.isPending}
        onConfirm={() => void finish()}
        onDismiss={() => setConfirming(false)}
      />
    </>
  );
}

export function CountDetailScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const count = useCount(String(id));
  return (
    <Screen>
      <QueryState query={count} loadingMessage="A carregar contagem…">
        {(data) => <CountBody count={data} />}
      </QueryState>
    </Screen>
  );
}

const styles = StyleSheet.create({
  actions: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  meta: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.md, alignItems: 'center' },
  muted: { color: colors.textMuted },
  input: {
    width: 110,
    height: 36,
    borderWidth: 1,
    borderColor: colors.borderStrong,
    borderRadius: radius.sm,
    paddingHorizontal: spacing.sm,
    textAlign: 'right',
    fontSize: 13,
    color: colors.ink,
    fontFamily: fontFamily(500),
    backgroundColor: colors.white,
  },
  inputError: { borderColor: colors.error },
});
