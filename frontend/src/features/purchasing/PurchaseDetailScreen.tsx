import { useLocalSearchParams, useRouter } from 'expo-router';
import { useEffect, useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { Portal, Text } from 'react-native-paper';

import { Card, Chip, Dialog, TextInput } from '@/components/paper';
import { Button } from '@/components/Button';
import { Cell, DataTable } from '@/components/DataTable';
import { IconButton } from '@/components/IconButton';
import { PageHeader } from '@/components/PageHeader';
import { QueryState } from '@/components/QueryState';
import { Screen } from '@/components/Screen';
import { SectionCard } from '@/components/SectionCard';
import { StatusChip } from '@/components/StatusChip';
import { usePermission } from '@/contexts/AuthContext';
import { useFeedback } from '@/contexts/FeedbackContext';
import { useParts } from '@/features/inventory/queries';
import { toDecimal } from '@/features/inventory/shared';
import { useDebounced } from '@/hooks/useDebounced';
import { getErrorMessage } from '@/services/api/errors';
import { colors, spacing } from '@/theme/tokens';
import type { PurchaseOrderDetail } from '@/types/api';
import { formatDate, formatDateTime, formatKz, formatQty } from '@/utils/format';

import { PURCHASE_TONE } from './PurchasesScreen';
import { usePurchaseAction, usePurchaseOrder, useReceiveGoods, useUpdatePurchaseOrder } from './queries';

type DraftLine = { part: string; name: string; sku: string; quantity: string; unit_cost: string };

const toDraft = (order: PurchaseOrderDetail): DraftLine[] =>
  order.items.map((i) => ({ part: i.part, name: i.part_name, sku: i.part_sku, quantity: String(Number(i.quantity)), unit_cost: i.unit_cost }));

/** Linhas do rascunho: peças do inventário, quantidade e custo estimado. */
function DraftEditor({ order }: { order: PurchaseOrderDetail }) {
  const update = useUpdatePurchaseOrder();
  const { notify } = useFeedback();
  const [lines, setLines] = useState<DraftLine[]>(() => toDraft(order));
  const [dirty, setDirty] = useState(false);
  const [term, setTerm] = useState('');
  const search = useDebounced(term.trim());
  const parts = useParts({ search: search || undefined, is_active: true });
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setLines(toDraft(order));
    setDirty(false);
  }, [order]);

  const change = (next: DraftLine[]) => {
    setLines(next);
    setDirty(true);
  };
  const valid = lines.every((l) => toDecimal(l.quantity) && Number(toDecimal(l.quantity)) > 0 && toDecimal(l.unit_cost || '0') !== null);

  const save = async () => {
    setError(null);
    try {
      await update.mutateAsync({
        id: order.id,
        input: { items: lines.map((l) => ({ part: l.part, quantity: toDecimal(l.quantity)!, unit_cost: toDecimal(l.unit_cost || '0') })) },
      });
      notify('Rascunho guardado.');
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  return (
    <SectionCard title="Linhas do pedido" icon="boxes-stacked">
      <View style={styles.section}>
        {lines.map((line, index) => (
          <View key={line.part} style={styles.lineRow}>
            <View style={styles.grow}>
              <Text>{line.name}</Text>
              <Text style={styles.muted}>{line.sku}</Text>
            </View>
            <TextInput dense mode="outlined" label="Qtd." keyboardType="decimal-pad" value={line.quantity} onChangeText={(v) => change(lines.map((l, i) => (i === index ? { ...l, quantity: v } : l)))} style={styles.small} />
            <TextInput dense mode="outlined" label="Custo (Kz)" keyboardType="decimal-pad" value={line.unit_cost} onChangeText={(v) => change(lines.map((l, i) => (i === index ? { ...l, unit_cost: v } : l)))} style={styles.money} />
            <IconButton icon="delete-outline" accessibilityLabel="Remover linha" onPress={() => change(lines.filter((_, i) => i !== index))} />
          </View>
        ))}
        {lines.length === 0 ? <Text style={styles.muted}>Sem linhas. Procure a peça abaixo.</Text> : null}
        <TextInput dense mode="outlined" label="Acrescentar peça do inventário" value={term} onChangeText={setTerm} left={<TextInput.Icon icon="magnify" />} />
        <View style={styles.chips}>
          {(parts.data?.results ?? [])
            .filter((p) => !lines.some((l) => l.part === p.id))
            .slice(0, 8)
            .map((p) => (
              <Chip
                key={p.id}
                compact
                icon="plus"
                onPress={() => change([...lines, { part: p.id, name: p.name, sku: p.sku, quantity: '1', unit_cost: p.average_cost ?? '0' }])}
              >
                {p.name} · stock {formatQty(p.quantity, p.unit)}
                {p.low_stock ? ' · baixo' : ''}
              </Chip>
            ))}
        </View>
        {error ? <Text style={styles.error}>{error}</Text> : null}
        {dirty ? (
          <View style={styles.row}>
            <Button mode="contained" icon="content-save-outline" disabled={!valid || update.isPending} loading={update.isPending} onPress={() => void save()}>
              Guardar linhas
            </Button>
          </View>
        ) : null}
      </View>
    </SectionCard>
  );
}

function ReceiveDialog({ order, visible, onDismiss }: { order: PurchaseOrderDetail; visible: boolean; onDismiss: () => void }) {
  const receive = useReceiveGoods();
  const { notify } = useFeedback();
  const missing = order.items.filter((i) => Number(i.received_quantity) < Number(i.quantity));
  const [quantities, setQuantities] = useState<Record<string, string>>({});
  const [document, setDocument] = useState('');
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!visible) return;
    setQuantities(Object.fromEntries(missing.map((i) => [i.id, String(Number(i.quantity) - Number(i.received_quantity))])));
    setDocument('');
    setError(null);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [visible]);

  const lines = missing
    .map((i) => ({ item: i.id, quantity: toDecimal(quantities[i.id] ?? '') }))
    .filter((l): l is { item: string; quantity: string } => l.quantity !== null && Number(l.quantity) > 0);

  const submit = async () => {
    setError(null);
    try {
      await receive.mutateAsync({ id: order.id, input: { lines, supplier_document: document.trim() } });
      notify('Mercadoria recebida: stock actualizado.');
      onDismiss();
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  return (
    <Portal>
      <Dialog visible={visible} onDismiss={onDismiss} style={styles.dialog}>
        <Dialog.Title>Receber mercadoria</Dialog.Title>
        <Dialog.Content style={styles.section}>
          <Text style={styles.muted}>Indique o que chegou (0 para o que ainda não veio). Entra em stock ao custo do pedido.</Text>
          {missing.map((i) => (
            <View key={i.id} style={styles.lineRow}>
              <View style={styles.grow}>
                <Text>{i.part_name}</Text>
                <Text style={styles.muted}>
                  Recebido {formatQty(i.received_quantity)} de {formatQty(i.quantity, i.part_unit)}
                </Text>
              </View>
              <TextInput dense mode="outlined" label="Chegou" keyboardType="decimal-pad" value={quantities[i.id] ?? ''} onChangeText={(v) => setQuantities({ ...quantities, [i.id]: v })} style={styles.small} />
            </View>
          ))}
          <TextInput dense mode="outlined" label="Guia / factura do fornecedor" value={document} onChangeText={setDocument} />
          {error ? <Text style={styles.error}>{error}</Text> : null}
        </Dialog.Content>
        <Dialog.Actions>
          <Button onPress={onDismiss}>Cancelar</Button>
          <Button mode="contained" disabled={lines.length === 0 || receive.isPending} loading={receive.isPending} onPress={() => void submit()}>
            Dar entrada
          </Button>
        </Dialog.Actions>
      </Dialog>
    </Portal>
  );
}

type Prompt = 'reject' | 'cancel' | null;

function PurchaseView({ order }: { order: PurchaseOrderDetail }) {
  const router = useRouter();
  const canManage = usePermission('purchases.manage');
  const canApprove = usePermission('purchases.approve');
  const canReceive = usePermission('purchases.receive');
  const act = usePurchaseAction();
  const { notify, notifyError } = useFeedback();
  const [prompt, setPrompt] = useState<Prompt>(null);
  const [text, setText] = useState('');
  const [receiving, setReceiving] = useState(false);
  const draft = order.status === 'RASCUNHO';

  const run = (input: Parameters<typeof act.mutateAsync>[0], message: string) =>
    act
      .mutateAsync(input)
      .then(() => {
        notify(message);
        setPrompt(null);
        setText('');
      })
      .catch(notifyError);

  return (
    <View style={styles.view}>
      <Card mode="outlined" style={styles.card}>
        <Card.Content style={styles.header}>
          <View style={styles.grow}>
            <Text style={styles.number}>{order.number}</Text>
            <Text variant="titleMedium">{order.supplier.name}</Text>
            <Text style={styles.muted}>
              Criado {formatDate(order.created_at)}
              {order.created_by ? ` por ${order.created_by}` : ''}
              {order.expected_date ? ` · entrega prevista ${formatDate(order.expected_date)}` : ''}
            </Text>
            {order.submitted_at ? (
              <Text style={styles.muted}>
                Submetido {formatDateTime(order.submitted_at)}
                {order.submitted_by ? ` por ${order.submitted_by}` : ''}
              </Text>
            ) : null}
            {order.decided_at ? (
              <Text style={styles.muted}>
                {order.status === 'REJEITADO' ? 'Rejeitado' : 'Aprovado'} {formatDateTime(order.decided_at)}
                {order.decided_by ? ` por ${order.decided_by}` : ''}
                {order.decision_note ? ` · ${order.decision_note}` : ''}
              </Text>
            ) : order.decision_note ? (
              <Text style={styles.muted}>{order.decision_note}</Text>
            ) : null}
          </View>
          <View style={styles.headerRight}>
            <StatusChip label={order.status_label} tone={PURCHASE_TONE[order.status]} />
            <Text style={styles.total}>{formatKz(order.total)}</Text>
            <Text style={styles.muted}>estimado</Text>
          </View>
        </Card.Content>
        <Card.Actions style={styles.actions}>
          {canManage && draft ? (
            <Button mode="contained" icon="send-outline" disabled={order.items.length === 0 || act.isPending} onPress={() => void run({ id: order.id, action: 'submit' }, 'Pedido enviado para aprovação.')}>
              Submeter para aprovação
            </Button>
          ) : null}
          {canApprove && order.status === 'PENDENTE' ? (
            <>
              <Button mode="contained" icon="check" disabled={act.isPending} onPress={() => void run({ id: order.id, action: 'decide', body: { approve: true } }, 'Compra aprovada.')}>
                Aprovar
              </Button>
              <Button mode="outlined" icon="close" onPress={() => setPrompt('reject')}>
                Rejeitar
              </Button>
            </>
          ) : null}
          {canReceive && (order.status === 'APROVADO' || order.status === 'PARCIAL') ? (
            <Button mode="contained" icon="truck" onPress={() => setReceiving(true)}>
              Receber mercadoria
            </Button>
          ) : null}
          {canManage && ['RASCUNHO', 'PENDENTE', 'APROVADO'].includes(order.status) ? (
            <Button mode="text" textColor={colors.error} onPress={() => setPrompt('cancel')}>
              Cancelar pedido
            </Button>
          ) : null}
        </Card.Actions>
      </Card>

      {canManage && draft ? (
        <DraftEditor order={order} />
      ) : (
        <SectionCard title="Linhas" icon="boxes-stacked" flush>
          <DataTable
            rows={order.items}
            rowKey={(i) => i.id}
            columns={[
              {
                key: 'part',
                title: 'Peça',
                flex: 2,
                minWidth: 200,
                render: (i) => (
                  <Cell strong sub={[i.part_sku, ...i.part_requests.map((r) => `para ${r.order_number}`)].join(' · ')}>
                    {i.part_name}
                  </Cell>
                ),
              },
              { key: 'qty', title: 'Pedido', align: 'right', minWidth: 90, render: (i) => <Cell>{formatQty(i.quantity, i.part_unit)}</Cell> },
              { key: 'cost', title: 'Custo', align: 'right', minWidth: 110, render: (i) => <Cell>{formatKz(i.unit_cost)}</Cell> },
              {
                key: 'received',
                title: 'Recebido',
                align: 'right',
                minWidth: 110,
                render: (i) => {
                  const done = Number(i.received_quantity) >= Number(i.quantity);
                  return <StatusChip label={formatQty(i.received_quantity)} tone={done ? 'success' : Number(i.received_quantity) > 0 ? 'progress' : 'warning'} />;
                },
              },
            ]}
          />
        </SectionCard>
      )}

      {order.receipts.length ? (
        <SectionCard title="Recepções" icon="truck">
          <View style={styles.section}>
            {order.receipts.map((r) => (
              <View key={r.id}>
                <Text>
                  {formatDateTime(r.created_at)}
                  {r.received_by ? ` · ${r.received_by}` : ''}
                  {r.supplier_document ? ` · ${r.supplier_document}` : ''}
                </Text>
                <Text style={styles.muted}>{r.lines.map((l) => `${l.part_name} × ${formatQty(l.quantity)}`).join(' · ')}</Text>
              </View>
            ))}
          </View>
        </SectionCard>
      ) : null}

      <Button icon="arrow-left" onPress={() => router.push('/purchases')}>
        Compras
      </Button>

      <ReceiveDialog order={order} visible={receiving} onDismiss={() => setReceiving(false)} />
      <Portal>
        <Dialog visible={prompt !== null} onDismiss={() => setPrompt(null)} style={styles.dialog}>
          <Dialog.Title>{prompt === 'reject' ? 'Rejeitar compra' : 'Cancelar pedido de compra'}</Dialog.Title>
          <Dialog.Content>
            <TextInput mode="outlined" label="Motivo *" value={text} onChangeText={setText} />
          </Dialog.Content>
          <Dialog.Actions>
            <Button onPress={() => setPrompt(null)}>Voltar</Button>
            <Button
              mode="contained"
              disabled={!text.trim() || act.isPending}
              loading={act.isPending}
              onPress={() =>
                void run(
                  prompt === 'reject'
                    ? { id: order.id, action: 'decide', body: { approve: false, note: text.trim() } }
                    : { id: order.id, action: 'cancel', body: { reason: text.trim() } },
                  prompt === 'reject' ? 'Compra rejeitada.' : 'Pedido de compra cancelado.',
                )
              }
            >
              Confirmar
            </Button>
          </Dialog.Actions>
        </Dialog>
      </Portal>
    </View>
  );
}

export function PurchaseDetailScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const order = usePurchaseOrder(String(id));
  return (
    <Screen>
      <PageHeader title="Pedido de compra" subtitle="Linhas, aprovação e recepção da mercadoria." />
      <QueryState query={order} loadingMessage="A carregar pedido de compra…">
        {(detail) => <PurchaseView order={detail} />}
      </QueryState>
    </Screen>
  );
}

const styles = StyleSheet.create({
  view: { gap: spacing.md },
  card: { backgroundColor: colors.white },
  header: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.lg, alignItems: 'flex-start' },
  headerRight: { alignItems: 'flex-end', gap: spacing.xs },
  number: { color: colors.textMuted, fontWeight: '600', letterSpacing: 0.5 },
  total: { fontSize: 22, fontWeight: '700', color: colors.navy900 },
  actions: { flexWrap: 'wrap', gap: spacing.sm, paddingHorizontal: spacing.md, paddingBottom: spacing.md },
  section: { gap: spacing.sm },
  lineRow: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: spacing.sm, borderBottomWidth: 1, borderBottomColor: colors.border, paddingBottom: spacing.sm },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.xs },
  row: { flexDirection: 'row', gap: spacing.sm },
  grow: { flexGrow: 1, flexBasis: 200 },
  small: { width: 100 },
  money: { width: 140 },
  muted: { color: colors.textMuted },
  error: { color: colors.error },
  dialog: { maxWidth: 560, width: '94%', alignSelf: 'center' },
});
