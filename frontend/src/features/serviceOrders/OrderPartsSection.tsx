import { useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { Portal, Text } from 'react-native-paper';

import { Dialog, TextInput } from '@/components/paper';
import { Button } from '@/components/Button';
import { Cell, DataTable } from '@/components/DataTable';
import { SectionCard } from '@/components/SectionCard';
import { StatusChip } from '@/components/StatusChip';
import { usePermission } from '@/contexts/AuthContext';
import { useFeedback } from '@/contexts/FeedbackContext';
import { toDecimal } from '@/features/inventory/shared';
import { getErrorMessage } from '@/services/api/errors';
import { colors, spacing } from '@/theme/tokens';
import type { OrderLine, ServiceOrderDetail } from '@/types/api';
import { formatQty } from '@/utils/format';

import { OrderPartRequests, RequestPartDialog } from './PartRequests';
import { useMoveOrderParts, usePartRequests } from './queries';

// Estados em que a oficina retira ou devolve peças (igual ao backend).
const PARTS_STATUSES = ['APROVADA', 'EM_EXECUCAO', 'AGUARDANDO_PECAS', 'CONTROLO_QUALIDADE'];

type Move = { line: OrderLine; action: 'issue-parts' | 'return-parts' };

function MoveDialog({ order, move, onDismiss }: { order: ServiceOrderDetail; move: Move | null; onDismiss: () => void }) {
  const mutation = useMoveOrderParts();
  const { notify } = useFeedback();
  const [quantity, setQuantity] = useState('');
  const [error, setError] = useState<string | null>(null);
  if (!move) return null;
  const issue = move.action === 'issue-parts';
  const max = issue
    ? Number(move.line.quantity) - Number(move.line.issued_quantity)
    : Number(move.line.issued_quantity);
  const text = quantity || String(max);
  const value = toDecimal(text);
  const valid = value !== null && Number(value) > 0 && Number(value) <= max;

  const submit = async () => {
    if (!valid) return;
    setError(null);
    try {
      await mutation.mutateAsync({ id: order.id, action: move.action, input: { lines: [{ item: move.line.id, quantity: value! }] } });
      notify(issue ? 'Peças aplicadas: stock actualizado.' : 'Peças devolvidas ao stock.');
      setQuantity('');
      onDismiss();
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  return (
    <Portal>
      <Dialog visible onDismiss={onDismiss} style={styles.dialog}>
        <Dialog.Title>{issue ? 'Aplicar peças' : 'Devolver peças ao stock'}</Dialog.Title>
        <Dialog.Content style={styles.content}>
          <Text>
            {move.line.description}
            {move.line.part_sku ? ` · ${move.line.part_sku}` : ''}
          </Text>
          <Text style={styles.muted}>
            {issue
              ? `Sai do estoque. Faltam aplicar ${formatQty(max)} de ${formatQty(move.line.quantity)} aprovadas.`
              : `Voltam ao estoque. Aplicadas: ${formatQty(max)}.`}
          </Text>
          <TextInput mode="outlined" dense label="Quantidade" keyboardType="decimal-pad" value={text} onChangeText={setQuantity} error={!valid} />
          {error ? <Text style={styles.error}>{error}</Text> : null}
        </Dialog.Content>
        <Dialog.Actions>
          <Button onPress={onDismiss}>Cancelar</Button>
          <Button mode="contained" disabled={!valid || mutation.isPending} loading={mutation.isPending} onPress={() => void submit()}>
            {issue ? 'Aplicar' : 'Devolver'}
          </Button>
        </Dialog.Actions>
      </Dialog>
    </Portal>
  );
}

/**
 * Peças do stock na OS: quanto foi aprovado e quanto já saiu do
 * armazém. A saída é feita quando a peça é aplicada; o que sobrar volta ao stock.
 */
export function OrderPartsSection({ order }: { order: ServiceOrderDetail }) {
  const canIssue = usePermission('inventory.issue');
  const canRequest = usePermission('part_requests.create');
  const [move, setMove] = useState<Move | null>(null);
  const [requesting, setRequesting] = useState<OrderLine | null>(null);
  const lines = order.items.filter((line) => line.part);
  const requests = usePartRequests({ service_order: order.id }, lines.length > 0);
  if (lines.length === 0) return null;
  const inProgress = PARTS_STATUSES.includes(order.status);
  // Por pedir = aprovado − aplicado − pedidos em aberto (o servidor confirma).
  const requestable = (line: OrderLine) =>
    Number(line.quantity) -
    Number(line.issued_quantity) -
    (requests.data?.results ?? [])
      .filter((r) => r.item === line.id && ['PENDENTE', 'VALIDADO', 'RESERVADO', 'SEM_STOCK'].includes(r.status))
      .reduce((sum, r) => sum + Number(r.quantity), 0);
  const pending = inProgress ? lines.filter((l) => Number(l.issued_quantity) < Number(l.quantity)).length : 0;

  return (
    <SectionCard title="Peças do stock" icon="boxes-stacked" tag={pending ? `${pending} por aplicar` : undefined} flush>
      <DataTable
        rows={lines}
        rowKey={(l) => l.id}
        columns={[
          { key: 'part', title: 'Peça', flex: 2, minWidth: 200, render: (l) => <Cell strong sub={l.part_sku ?? undefined}>{l.description}</Cell> },
          { key: 'approved', title: 'Aprovado', align: 'right', minWidth: 90, render: (l) => <Cell>{formatQty(l.quantity)}</Cell> },
          {
            key: 'issued',
            title: 'Aplicado',
            align: 'right',
            minWidth: 110,
            render: (l) => {
              const done = Number(l.issued_quantity) >= Number(l.quantity);
              return <StatusChip label={formatQty(l.issued_quantity)} tone={done ? 'success' : Number(l.issued_quantity) > 0 ? 'progress' : 'warning'} />;
            },
          },
          {
            key: 'actions',
            title: '',
            align: 'right',
            minWidth: 210,
            render: (l) =>
              inProgress && (canIssue || canRequest) ? (
                <View style={styles.actions}>
                  {canRequest && requestable(l) > 0 ? (
                    <Button compact mode="outlined" icon="dolly" onPress={() => setRequesting(l)}>
                      Pedir
                    </Button>
                  ) : null}
                  {canIssue && Number(l.issued_quantity) < Number(l.quantity) ? (
                    <Button compact mode="contained" onPress={() => setMove({ line: l, action: 'issue-parts' })}>
                      Aplicar
                    </Button>
                  ) : null}
                  {canIssue && Number(l.issued_quantity) > 0 ? (
                    <Button compact mode="outlined" onPress={() => setMove({ line: l, action: 'return-parts' })}>
                      Devolver
                    </Button>
                  ) : null}
                </View>
              ) : null,
          },
        ]}
      />
      <MoveDialog order={order} move={move} onDismiss={() => setMove(null)} />
      <RequestPartDialog
        orderId={order.id}
        line={requesting}
        tasks={order.tasks}
        remaining={requesting ? requestable(requesting) : 0}
        onDismiss={() => setRequesting(null)}
      />
    </SectionCard>
  );
}

const styles = StyleSheet.create({
  actions: { flexDirection: 'row', gap: spacing.sm },
  dialog: { maxWidth: 480, width: '94%', alignSelf: 'center' },
  content: { gap: spacing.md },
  muted: { color: colors.textMuted },
  error: { color: colors.error },
});
