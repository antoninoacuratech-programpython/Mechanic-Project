import { useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { Dialog, IconButton, Portal, Text, TextInput } from 'react-native-paper';

import { Button } from '@/components/Button';
import { Cell, DataTable } from '@/components/DataTable';
import { PageHeader } from '@/components/PageHeader';
import { QueryState } from '@/components/QueryState';
import { Screen } from '@/components/Screen';
import { SectionCard } from '@/components/SectionCard';
import { StatusChip } from '@/components/StatusChip';
import { usePermission } from '@/contexts/AuthContext';
import { useFeedback } from '@/contexts/FeedbackContext';
import { getErrorMessage } from '@/services/api/errors';
import { fontFamily } from '@/theme/fonts';
import { colors, spacing } from '@/theme/tokens';
import type { PartDetail, StockLevel, StockMovement } from '@/types/api';
import { formatDateTime, formatKz, formatQty } from '@/utils/format';

import { PartFormDialog, StockActionDialog, type StockMode } from './dialogs';
import { useMovements, usePart, useReverseMovement } from './queries';
import { MOVEMENT_TONE } from './shared';

function ReverseDialog({ movement, onDismiss }: { movement: StockMovement | null; onDismiss: () => void }) {
  const reverse = useReverseMovement();
  const { notify } = useFeedback();
  const [reason, setReason] = useState('');
  const [error, setError] = useState<string | null>(null);
  if (!movement) return null;

  const submit = async () => {
    setError(null);
    try {
      await reverse.mutateAsync({ id: movement.id, reason: reason.trim() });
      notify('Movimento corrigido com o movimento inverso.');
      setReason('');
      onDismiss();
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  return (
    <Portal>
      <Dialog visible onDismiss={onDismiss} style={styles.dialog}>
        <Dialog.Title>Corrigir movimento</Dialog.Title>
        <Dialog.Content style={styles.dialogContent}>
          <Text>
            {movement.movement_type_label} de {formatQty(movement.quantity, movement.part.unit)} em {movement.workshop.name},{' '}
            {formatDateTime(movement.created_at)}.
          </Text>
          <Text style={styles.muted}>É registado o movimento inverso; o original fica no histórico.</Text>
          <TextInput mode="outlined" dense label="Motivo (obrigatório)" value={reason} onChangeText={setReason} />
          {error ? <Text style={styles.error}>{error}</Text> : null}
        </Dialog.Content>
        <Dialog.Actions>
          <Button onPress={onDismiss}>Cancelar</Button>
          <Button mode="contained" disabled={!reason.trim() || reverse.isPending} loading={reverse.isPending} onPress={() => void submit()}>
            Corrigir
          </Button>
        </Dialog.Actions>
      </Dialog>
    </Portal>
  );
}

function Summary({ part }: { part: PartDetail }) {
  const items: [string, string][] = [
    ['Stock total', formatQty(part.total_quantity, part.unit)],
    ['Stock mínimo', formatQty(part.min_stock, part.unit)],
    ['Custo médio', formatKz(part.average_cost)],
    ['Preço de venda', formatKz(part.sale_price)],
  ];
  return (
    <View style={styles.summary}>
      {items.map(([label, value]) => (
        <View key={label} style={styles.kpi}>
          <Text style={styles.kpiLabel}>{label}</Text>
          <Text style={styles.kpiValue}>{value}</Text>
        </View>
      ))}
    </View>
  );
}

function PartBody({ part }: { part: PartDetail }) {
  const canManage = usePermission('inventory.manage');
  const canAdjust = usePermission('inventory.adjust');
  const movements = useMovements({ part: part.id });
  const [editing, setEditing] = useState(false);
  const [mode, setMode] = useState<StockMode | null>(null);
  const [level, setLevel] = useState<StockLevel | null>(null);
  const [reversing, setReversing] = useState<StockMovement | null>(null);

  return (
    <>
      <PageHeader
        title={part.name}
        subtitle={`${part.sku} · ${part.unit_label}`}
        actions={
          <View style={styles.actions}>
            {canAdjust ? (
              <>
                <Button mode="contained" icon="plus" onPress={() => setMode('receive')}>
                  Entrada
                </Button>
                <Button mode="outlined" icon="scale-balance" onPress={() => setMode('adjust')}>
                  Ajuste
                </Button>
                <Button mode="outlined" icon="swap-horizontal" onPress={() => setMode('transfer')}>
                  Transferir
                </Button>
              </>
            ) : null}
            {canManage ? (
              <Button mode="outlined" icon="pencil-outline" onPress={() => setEditing(true)}>
                Editar
              </Button>
            ) : null}
          </View>
        }
      />
      <View style={styles.meta}>
        <Text style={styles.sku}>{part.sku}</Text>
        {[part.brand, part.manufacturer_ref && `Ref. ${part.manufacturer_ref}`, part.category?.name].filter(Boolean).map((t) => (
          <Text key={String(t)} style={styles.muted}>
            {t}
          </Text>
        ))}
        {!part.is_active ? <StatusChip label="Inactiva" tone="danger" /> : null}
      </View>
      <Summary part={part} />

      <SectionCard title="Stock por oficina" icon="warehouse" tag={part.levels.length} flush>
        {part.levels.length === 0 ? (
          <Text style={styles.empty}>Ainda sem stock. Registe uma entrada.</Text>
        ) : (
          <DataTable
            rows={part.levels}
            rowKey={(l) => l.id}
            columns={[
              { key: 'workshop', title: 'Oficina', flex: 1.5, minWidth: 180, render: (l) => <Cell strong>{l.workshop.name}</Cell> },
              { key: 'location', title: 'Localização', minWidth: 140, render: (l) => <Cell>{l.location || '—'}</Cell> },
              {
                key: 'qty',
                title: 'Quantidade',
                align: 'right',
                minWidth: 120,
                render: (l) => {
                  const low = l.effective_min !== null && Number(l.quantity) <= Number(l.effective_min);
                  return low ? <StatusChip label={formatQty(l.quantity, part.unit)} tone="warning" /> : <Cell strong>{formatQty(l.quantity, part.unit)}</Cell>;
                },
              },
              { key: 'min', title: 'Mínimo', align: 'right', minWidth: 100, render: (l) => <Cell sub={l.min_stock === null ? 'da peça' : undefined}>{formatQty(l.effective_min, part.unit)}</Cell> },
              {
                key: 'edit',
                title: '',
                align: 'right',
                minWidth: 60,
                render: (l) =>
                  canManage ? (
                    <IconButton
                      icon="pencil-outline"
                      size={18}
                      iconColor={colors.navy}
                      accessibilityLabel={`Mínimo e localização em ${l.workshop.name}`}
                      onPress={() => {
                        setLevel(l);
                        setMode('level');
                      }}
                    />
                  ) : null,
              },
            ]}
          />
        )}
      </SectionCard>

      <SectionCard title="Histórico de movimentos" icon="right-left" flush>
        <QueryState query={movements} loadingMessage="A carregar movimentos…">
          {(page) =>
            page.results.length === 0 ? (
              <Text style={styles.empty}>Sem movimentos.</Text>
            ) : (
              <DataTable
                rows={page.results}
                rowKey={(m) => m.id}
                total={page.count}
                columns={[
                  { key: 'date', title: 'Data', minWidth: 140, render: (m) => <Cell sub={m.created_by ?? undefined}>{formatDateTime(m.created_at)}</Cell> },
                  { key: 'workshop', title: 'Oficina', minWidth: 130, render: (m) => <Cell>{m.workshop.name}</Cell> },
                  { key: 'type', title: 'Tipo', minWidth: 170, render: (m) => <StatusChip label={m.movement_type_label} tone={MOVEMENT_TONE[m.movement_type]} /> },
                  { key: 'qty', title: 'Qtd.', align: 'right', minWidth: 90, render: (m) => <Cell strong>{formatQty(m.signed_quantity, part.unit)}</Cell> },
                  { key: 'balance', title: 'Saldo', align: 'right', minWidth: 90, render: (m) => <Cell>{formatQty(m.balance_after, part.unit)}</Cell> },
                  { key: 'cost', title: 'Custo unit.', align: 'right', minWidth: 120, render: (m) => <Cell>{m.unit_cost ? formatKz(m.unit_cost) : '—'}</Cell> },
                  { key: 'reason', title: 'Motivo', flex: 1.5, minWidth: 180, render: (m) => <Cell sub={m.is_reversed ? 'Corrigido' : undefined}>{m.reason || m.reference_type_label}</Cell> },
                  {
                    key: 'reverse',
                    title: '',
                    align: 'right',
                    minWidth: 60,
                    render: (m) =>
                      canAdjust && !m.is_reversed && m.reference_type !== 'REVERSAL' ? (
                        <IconButton icon="rotate-left" size={18} iconColor={colors.navy} accessibilityLabel="Corrigir movimento" onPress={() => setReversing(m)} />
                      ) : null,
                  },
                ]}
              />
            )
          }
        </QueryState>
      </SectionCard>

      <PartFormDialog visible={editing} part={part} onDismiss={() => setEditing(false)} />
      <StockActionDialog
        part={part}
        mode={mode}
        level={mode === 'level' ? level : null}
        onDismiss={() => {
          setMode(null);
          setLevel(null);
        }}
      />
      <ReverseDialog movement={reversing} onDismiss={() => setReversing(null)} />
    </>
  );
}

export function PartDetailScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const part = usePart(String(id));
  return (
    <Screen>
      <QueryState query={part} loadingMessage="A carregar peça…">
        {(data) => <PartBody part={data} />}
      </QueryState>
    </Screen>
  );
}

const styles = StyleSheet.create({
  actions: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  meta: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.md, alignItems: 'center' },
  sku: { color: colors.navy, fontFamily: fontFamily(600), fontWeight: '600' },
  summary: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.md },
  kpi: {
    flexGrow: 1,
    flexBasis: 180,
    backgroundColor: colors.white,
    borderRadius: 6,
    padding: spacing.lg,
    gap: 4,
    borderLeftWidth: 4,
    borderLeftColor: colors.orange500,
  },
  kpiLabel: { color: colors.textMuted, fontSize: 12 },
  kpiValue: { color: colors.ink, fontSize: 20, fontFamily: fontFamily(600), fontWeight: '600', fontVariant: ['tabular-nums'] },
  empty: { color: colors.textMuted, padding: spacing.lg },
  dialog: { maxWidth: 520, width: '94%', alignSelf: 'center' },
  dialogContent: { gap: spacing.md },
  muted: { color: colors.textMuted },
  error: { color: colors.error },
});
