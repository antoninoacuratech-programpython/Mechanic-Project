import { useRouter } from 'expo-router';
import { useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { Portal, Text } from 'react-native-paper';

import { SegmentedButtons } from '@/components/SegmentedButtons';
import { Dialog, TextInput } from '@/components/paper';
import { Button } from '@/components/Button';
import { Cell, DataTable } from '@/components/DataTable';
import { EmptyState } from '@/components/EmptyState';
import { PageHeader } from '@/components/PageHeader';
import { QueryState } from '@/components/QueryState';
import { Screen } from '@/components/Screen';
import { SectionCard } from '@/components/SectionCard';
import { StatusChip } from '@/components/StatusChip';
import { useAuth, usePermission } from '@/contexts/AuthContext';
import { useFeedback } from '@/contexts/FeedbackContext';
import { toDecimal } from '@/features/inventory/shared';
import { NewPurchaseDialog } from '@/features/purchasing/PurchasesScreen';
import { getErrorMessage } from '@/services/api/errors';
import { colors, spacing, type StatusTone } from '@/theme/tokens';
import type { OrderLine, OrderTask, PartRequest, PartRequestStatus } from '@/types/api';
import { formatDateTime, formatQty } from '@/utils/format';

import { useCreatePartRequest, usePartRequestAction, usePartRequests } from './queries';

export const PART_REQUEST_TONE: Record<PartRequestStatus, StatusTone> = {
  PENDENTE: 'warning',
  VALIDADO: 'info',
  RESERVADO: 'progress',
  SEM_STOCK: 'danger',
  ENTREGUE: 'success',
  REJEITADO: 'delivered',
  CANCELADO: 'delivered',
};

const OPEN: PartRequestStatus[] = ['PENDENTE', 'VALIDADO', 'RESERVADO', 'SEM_STOCK'];

type Prompt = { request: PartRequest; kind: 'reject' | 'cancel' } | null;

/** Acções do pedido conforme o estado e as permissões (o servidor volta a verificar). */
function RequestActions({ request, onPrompt }: { request: PartRequest; onPrompt: (p: Prompt) => void }) {
  const canValidate = usePermission('part_requests.validate');
  const canStock = usePermission('inventory.issue');
  const canBuy = usePermission('purchases.manage');
  const router = useRouter();
  const [buying, setBuying] = useState(false);
  const { session } = useAuth();
  const act = usePartRequestAction();
  const { notify, notifyError } = useFeedback();
  const mine = request.requested_by === session?.user.full_name;

  const run = (action: 'reserve' | 'deliver' | 'validate', message: string) =>
    act
      .mutateAsync(action === 'validate' ? { id: request.id, action, body: { approve: true } } : { id: request.id, action })
      .then((result) => notify(action === 'reserve' && result.status === 'SEM_STOCK' ? 'Sem stock livre: o pedido aguarda compra.' : message))
      .catch(notifyError);

  const open = OPEN.includes(request.status);
  return (
    <View style={styles.actions}>
      {canValidate && request.status === 'PENDENTE' ? (
        <>
          <Button compact mode="contained" disabled={act.isPending} onPress={() => void run('validate', 'Pedido validado.')}>
            Validar
          </Button>
          <Button compact mode="text" textColor={colors.error} onPress={() => onPrompt({ request, kind: 'reject' })}>
            Rejeitar
          </Button>
        </>
      ) : null}
      {canStock && (request.status === 'VALIDADO' || request.status === 'SEM_STOCK') ? (
        <Button compact mode="outlined" disabled={act.isPending} onPress={() => void run('reserve', 'Stock reservado.')}>
          {request.status === 'SEM_STOCK' ? 'Verificar stock' : 'Reservar'}
        </Button>
      ) : null}
      {canStock && (request.status === 'VALIDADO' || request.status === 'RESERVADO') ? (
        <Button compact mode="contained" disabled={act.isPending} onPress={() => void run('deliver', 'Peças entregues: stock actualizado.')}>
          Entregar
        </Button>
      ) : null}
      {request.status === 'SEM_STOCK' && request.purchase_order ? (
        <Button compact mode="text" icon="cart-outline" onPress={() => router.push(`/purchases/${request.purchase_order}`)}>
          {request.purchase_order_number}
        </Button>
      ) : null}
      {canBuy && request.status === 'SEM_STOCK' && !request.purchase_order ? (
        <Button compact mode="outlined" icon="cart-outline" onPress={() => setBuying(true)}>
          Comprar
        </Button>
      ) : null}
      <NewPurchaseDialog visible={buying} partRequests={[request.id]} onDismiss={() => setBuying(false)} />
      {open && (mine || canValidate || canStock) ? (
        <Button compact mode="text" onPress={() => onPrompt({ request, kind: 'cancel' })}>
          Cancelar
        </Button>
      ) : null}
    </View>
  );
}

function PromptDialog({ prompt, onDismiss }: { prompt: Prompt; onDismiss: () => void }) {
  const act = usePartRequestAction();
  const { notify } = useFeedback();
  const [text, setText] = useState('');
  const [error, setError] = useState<string | null>(null);
  if (!prompt) return null;
  const reject = prompt.kind === 'reject';

  const submit = async () => {
    setError(null);
    try {
      await act.mutateAsync(
        reject
          ? { id: prompt.request.id, action: 'validate', body: { approve: false, note: text.trim() } }
          : { id: prompt.request.id, action: 'cancel', body: { reason: text.trim() } },
      );
      notify(reject ? 'Pedido rejeitado.' : 'Pedido cancelado.');
      setText('');
      onDismiss();
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  return (
    <Portal>
      <Dialog visible onDismiss={onDismiss} style={styles.dialog}>
        <Dialog.Title>{reject ? 'Rejeitar pedido' : 'Cancelar pedido'}</Dialog.Title>
        <Dialog.Content style={styles.content}>
          <Text>
            {prompt.request.description} × {formatQty(prompt.request.quantity)} · {prompt.request.order_number}
          </Text>
          <TextInput mode="outlined" dense label={reject ? 'Motivo *' : 'Motivo (opcional)'} value={text} onChangeText={setText} />
          {error ? <Text style={styles.error}>{error}</Text> : null}
        </Dialog.Content>
        <Dialog.Actions>
          <Button onPress={onDismiss}>Voltar</Button>
          <Button mode="contained" disabled={(reject && !text.trim()) || act.isPending} loading={act.isPending} onPress={() => void submit()}>
            {reject ? 'Rejeitar' : 'Cancelar pedido'}
          </Button>
        </Dialog.Actions>
      </Dialog>
    </Portal>
  );
}

function RequestsTable({ rows, showOrder }: { rows: PartRequest[]; showOrder: boolean }) {
  const router = useRouter();
  const [prompt, setPrompt] = useState<Prompt>(null);
  return (
    <>
      <DataTable
        rows={rows}
        rowKey={(r) => r.id}
        onRowPress={showOrder ? (r) => router.push(`/orders/${r.service_order}`) : undefined}
        columns={[
          ...(showOrder
            ? [{ key: 'order', title: 'OS', minWidth: 150, render: (r: PartRequest) => <Cell strong sub={r.vehicle_plate}>{r.order_number}</Cell> }]
            : []),
          {
            key: 'part',
            title: 'Peça',
            flex: 2,
            minWidth: 200,
            render: (r) => (
              <Cell strong sub={[r.part_sku, r.part_location && `local ${r.part_location}`, r.task_title].filter(Boolean).join(' · ')}>
                {r.description}
              </Cell>
            ),
          },
          { key: 'qty', title: 'Qtd.', align: 'right', minWidth: 70, render: (r) => <Cell>{formatQty(r.quantity, r.part_unit)}</Cell> },
          {
            key: 'stock',
            title: 'Stock',
            align: 'right',
            minWidth: 80,
            render: (r) => <Cell>{r.stock_quantity === null ? '—' : formatQty(r.stock_quantity, r.part_unit)}</Cell>,
          },
          {
            key: 'status',
            title: 'Estado',
            minWidth: 190,
            render: (r) => (
              <View style={styles.statusCell}>
                <StatusChip label={r.status_label} tone={PART_REQUEST_TONE[r.status]} />
                <Text style={styles.small}>
                  {r.requested_by ?? '—'} · {formatDateTime(r.created_at)}
                </Text>
                {r.note ? <Text style={styles.small}>“{r.note}”</Text> : null}
                {r.status_note ? <Text style={styles.small}>{r.status_note}</Text> : null}
              </View>
            ),
          },
          { key: 'actions', title: '', align: 'right', minWidth: 230, interactive: true, render: (r) => <RequestActions request={r} onPrompt={setPrompt} /> },
        ]}
      />
      <PromptDialog prompt={prompt} onDismiss={() => setPrompt(null)} />
    </>
  );
}

/** Pedir peças de uma linha aprovada da OS. */
export function RequestPartDialog({
  orderId,
  line,
  tasks,
  remaining,
  onDismiss,
}: {
  orderId: string;
  line: OrderLine | null;
  tasks: OrderTask[];
  remaining: number;
  onDismiss: () => void;
}) {
  const create = useCreatePartRequest();
  const { notify } = useFeedback();
  const [quantity, setQuantity] = useState('');
  const [note, setNote] = useState('');
  const [taskId, setTaskId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  if (!line) return null;
  const text = quantity || String(remaining);
  const value = toDecimal(text);
  const valid = value !== null && Number(value) > 0 && Number(value) <= remaining;
  const openTasks = tasks.filter((t) => t.status !== 'CONCLUIDA');

  const submit = async () => {
    if (!valid) return;
    setError(null);
    try {
      const created = await create.mutateAsync({ service_order: orderId, item: line.id, quantity: value!, note: note.trim(), task: taskId });
      notify(created.status === 'PENDENTE' ? 'Pedido enviado ao chefe de oficina.' : 'Pedido enviado ao armazém.');
      setQuantity('');
      setNote('');
      setTaskId(null);
      onDismiss();
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  return (
    <Portal>
      <Dialog visible onDismiss={onDismiss} style={styles.dialog}>
        <Dialog.Title>Pedir peças</Dialog.Title>
        <Dialog.Content style={styles.content}>
          <Text>
            {line.description}
            {line.part_sku ? ` · ${line.part_sku}` : ''}
          </Text>
          <Text style={styles.muted}>Pode pedir até {formatQty(remaining)} (aprovadas e ainda não pedidas nem aplicadas).</Text>
          <TextInput mode="outlined" dense label="Quantidade" keyboardType="decimal-pad" value={text} onChangeText={setQuantity} error={!valid} />
          {openTasks.length ? (
            <SegmentedButtons
              value={taskId ?? ''}
              onValueChange={(v) => setTaskId(v || null)}
              buttons={[{ value: '', label: 'Sem tarefa' }, ...openTasks.slice(0, 3).map((t) => ({ value: t.id, label: t.title }))]}
            />
          ) : null}
          <TextInput mode="outlined" dense label="Observação (opcional)" value={note} onChangeText={setNote} />
          {error ? <Text style={styles.error}>{error}</Text> : null}
        </Dialog.Content>
        <Dialog.Actions>
          <Button onPress={onDismiss}>Voltar</Button>
          <Button mode="contained" disabled={!valid || create.isPending} loading={create.isPending} onPress={() => void submit()}>
            Pedir
          </Button>
        </Dialog.Actions>
      </Dialog>
    </Portal>
  );
}

/** Pedidos de peças de uma OS (no detalhe da OS). */
export function OrderPartRequests({ orderId }: { orderId: string }) {
  const requests = usePartRequests({ service_order: orderId });
  const rows = requests.data?.results ?? [];
  if (rows.length === 0) return null;
  const open = rows.filter((r) => OPEN.includes(r.status)).length;
  return (
    <SectionCard title="Pedidos de peças" icon="dolly" tag={open ? `${open} em aberto` : undefined} flush>
      <RequestsTable rows={rows} showOrder={false} />
    </SectionCard>
  );
}

type Tab = 'validate' | 'warehouse' | 'reserved' | 'open' | 'all';

const TAB_STATUS: Record<Tab, string | undefined> = {
  validate: 'PENDENTE',
  warehouse: 'VALIDADO,SEM_STOCK',
  reserved: 'RESERVADO',
  open: OPEN.join(','),
  all: undefined,
};

/** Fila de pedidos: o Chefe valida, o Armazém reserva e entrega, o Mecânico acompanha. */
export function PartRequestsScreen() {
  const canValidate = usePermission('part_requests.validate');
  const canStock = usePermission('inventory.issue');
  const [tab, setTab] = useState<Tab>(canStock ? 'warehouse' : canValidate ? 'validate' : 'open');
  const requests = usePartRequests({ status: TAB_STATUS[tab] });

  const buttons = [
    ...(canValidate ? [{ value: 'validate', label: 'Por validar' }] : []),
    ...(canStock ? [{ value: 'warehouse', label: 'Para o armazém' }, { value: 'reserved', label: 'Reservados' }] : []),
    { value: 'open', label: 'Em aberto' },
    { value: 'all', label: 'Todos' },
  ];

  return (
    <Screen>
      <PageHeader title="Pedidos de peças" subtitle="Mecânico pede, chefe valida, armazém reserva e entrega." />
      <SegmentedButtons value={tab} onValueChange={(v) => setTab(v as Tab)} buttons={buttons} />
      <QueryState query={requests} loadingMessage="A carregar pedidos…">
        {(page) =>
          page.results.length === 0 ? (
            <EmptyState icon="dolly" title="Sem pedidos" description="Os pedidos fazem-se na OS, nas linhas de peças aprovadas." />
          ) : (
            <SectionCard title="Pedidos" icon="dolly" tag={page.count} flush>
              <RequestsTable rows={page.results} showOrder />
            </SectionCard>
          )
        }
      </QueryState>
    </Screen>
  );
}

const styles = StyleSheet.create({
  actions: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.xs, justifyContent: 'flex-end' },
  statusCell: { gap: 2, alignItems: 'flex-start' },
  small: { fontSize: 11, color: colors.textMuted },
  dialog: { maxWidth: 520, width: '94%', alignSelf: 'center' },
  content: { gap: spacing.md },
  muted: { color: colors.textMuted },
  error: { color: colors.error },
});
