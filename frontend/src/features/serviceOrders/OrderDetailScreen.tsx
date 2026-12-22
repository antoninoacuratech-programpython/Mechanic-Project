import { useLocalSearchParams, useRouter } from 'expo-router';
import { useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { Portal, Text } from 'react-native-paper';

import { Card, Chip, Dialog, TextInput } from '@/components/paper';
import { Button } from '@/components/Button';

import { IconButton } from '@/components/IconButton';
import { PageHeader } from '@/components/PageHeader';
import { QueryState } from '@/components/QueryState';
import { Screen } from '@/components/Screen';
import { StatusChip } from '@/components/StatusChip';
import { useAuth, usePermission } from '@/contexts/AuthContext';
import { useFeedback } from '@/contexts/FeedbackContext';
import { useMechanics } from '@/features/mechanics/queries';
import { getErrorMessage } from '@/services/api/errors';
import { colors, radius, spacing, statusColors, type StatusTone } from '@/theme/tokens';
import type { OrderStatus, OrderTask, ServiceOrderDetail, TaskStatus } from '@/types/api';
import { formatDate, formatKz } from '@/utils/format';
import { nextStep } from '@/utils/nextStep';
import { orderHeadline } from '@/utils/orderTotal';

import { LinesTable } from './LinesTable';
import { OrderPartsSection } from './OrderPartsSection';
import { OrderPartRequests } from './PartRequests';
import { ReceptionSection } from './ReceptionSection';
import { QualitySection } from './QualitySection';
import { InvoiceSection } from '@/features/billing/InvoiceSection';
import { useInvoices } from '@/features/billing/queries';
import { ORDER_TONE, PRIORITY_TONE } from './OrdersScreen';
import {
  useCreateQuote,
  useCreateTask,
  useDeleteTask,
  useExceptionalStart,
  useOrder,
  useReopenOrder,
  useTransitionOrder,
  useWorkOnTask,
} from './queries';
import { QUOTE_TONE } from './QuoteEditorScreen';

/** Igual a TRANSITION_PERMISSION no backend: só para mostrar os botões certos. */
const TRANSITION_PERMISSION: Partial<Record<OrderStatus, string>> = {
  EM_DIAGNOSTICO: 'service_orders.manage',
  EM_EXECUCAO: 'service_orders.execute',
  AGUARDANDO_PECAS: 'service_orders.execute',
  CONTROLO_QUALIDADE: 'service_orders.execute',
  CONCLUIDA: 'service_orders.quality',
  ENTREGUE: 'service_orders.deliver',
  CANCELADA: 'service_orders.cancel',
};

function actionLabel(from: OrderStatus, to: OrderStatus): string {
  if (to === 'EM_EXECUCAO') {
    if (from === 'AGUARDANDO_PECAS') return 'Peças chegaram — retomar';
    if (from === 'CONTROLO_QUALIDADE') return 'Reprovar no controlo';
    return 'Iniciar execução';
  }
  return {
    EM_DIAGNOSTICO: 'Passar a diagnóstico',
    AGUARDANDO_PECAS: 'Aguardar peças',
    CONTROLO_QUALIDADE: 'Enviar para controlo de qualidade',
    CONCLUIDA: 'Concluir',
    ENTREGUE: 'Entregar ao cliente',
    CANCELADA: 'Cancelar OS',
  }[to as string] ?? to;
}

const TASK_TONE: Record<TaskStatus, StatusTone> = {
  PENDENTE: 'info',
  EM_CURSO: 'progress',
  PAUSADA: 'warning',
  CONCLUIDA: 'success',
};

function TransitionDialog({
  order,
  to,
  onDismiss,
}: {
  order: ServiceOrderDetail;
  to: OrderStatus | null;
  onDismiss: () => void;
}) {
  const transition = useTransitionOrder();
  const { notify } = useFeedback();
  const [reason, setReason] = useState('');
  const [mileage, setMileage] = useState('');
  const [error, setError] = useState<string | null>(null);
  const needsReason = to === 'CANCELADA' || (to === 'EM_EXECUCAO' && order.status === 'CONTROLO_QUALIDADE');
  const needsMileage = to === 'CONCLUIDA';

  const submit = async () => {
    if (!to) return;
    setError(null);
    try {
      await transition.mutateAsync({
        id: order.id,
        to,
        reason: reason.trim() || undefined,
        mileage_out: needsMileage ? Number(mileage) : undefined,
      });
      notify(`OS ${order.number}: ${actionLabel(order.status, to).toLowerCase()}.`);
      setReason('');
      setMileage('');
      onDismiss();
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  return (
    <Portal>
      <Dialog visible={to !== null} onDismiss={onDismiss} style={styles.dialog}>
        <Dialog.Title>{to ? actionLabel(order.status, to) : ''}</Dialog.Title>
        <Dialog.Content style={styles.dialogContent}>
          <Text style={styles.muted}>
            {order.number} · {order.vehicle.plate}
          </Text>
          {needsMileage ? (
            <TextInput
              mode="outlined"
              label="Quilometragem de saída (km)"
              keyboardType="number-pad"
              value={mileage}
              onChangeText={setMileage}
              placeholder={`Entrada: ${order.mileage_in.toLocaleString('pt-PT')} km`}
            />
          ) : null}
          <TextInput
            mode="outlined"
            label={needsReason ? 'Motivo (obrigatório)' : 'Nota (opcional)'}
            value={reason}
            onChangeText={setReason}
            multiline
          />
          {error ? <Text style={styles.error}>{error}</Text> : null}
        </Dialog.Content>
        <Dialog.Actions>
          <Button onPress={onDismiss}>Voltar</Button>
          <Button
            mode="contained"
            buttonColor={to === 'CANCELADA' ? colors.error : undefined}
            loading={transition.isPending}
            disabled={transition.isPending || (needsReason && !reason.trim()) || (needsMileage && !/^\d+$/.test(mileage))}
            onPress={() => void submit()}
          >
            Confirmar
          </Button>
        </Dialog.Actions>
      </Dialog>
    </Portal>
  );
}

function TaskRow({ task, canManage, onError }: { task: OrderTask; canManage: boolean; onError: (e: unknown) => void }) {
  const { session } = useAuth();
  const canWork = usePermission('tasks.work');
  const work = useWorkOnTask();
  const remove = useDeleteTask();
  // O Mecânico só trabalha nas suas tarefas (o backend confirma).
  const isMechanic = session?.role === 'MECHANIC';
  const mayWork = canWork && (!isMechanic || task.mechanic.user_id === session?.user.id);
  const act = (action: 'start' | 'pause' | 'complete') => work.mutateAsync({ id: task.id, action }).catch(onError);
  return (
    <View style={styles.task}>
      <View style={styles.grow}>
        <Text style={styles.taskTitle}>{task.title}</Text>
        <Text style={styles.muted}>
          {task.mechanic.full_name} · {Number(task.worked_hours).toLocaleString('pt-PT')} h trabalhadas
          {task.estimated_hours ? ` de ${Number(task.estimated_hours)} h previstas` : ''}
        </Text>
      </View>
      <StatusChip label={task.status_label} tone={TASK_TONE[task.status]} />
      {mayWork && (task.status === 'PENDENTE' || task.status === 'PAUSADA') ? (
        <Button compact icon="play" onPress={() => void act('start')}>
          {task.status === 'PAUSADA' ? 'Retomar' : 'Iniciar'}
        </Button>
      ) : null}
      {mayWork && task.status === 'EM_CURSO' ? (
        <Button compact icon="pause" onPress={() => void act('pause')}>
          Pausar
        </Button>
      ) : null}
      {mayWork && (task.status === 'EM_CURSO' || task.status === 'PAUSADA') ? (
        <Button compact icon="check" onPress={() => void act('complete')}>
          Concluir
        </Button>
      ) : null}
      {canManage && task.status === 'PENDENTE' && Number(task.worked_hours) === 0 ? (
        <IconButton icon="delete-outline" size={18} accessibilityLabel="Remover tarefa" onPress={() => remove.mutateAsync(task.id).catch(onError)} />
      ) : null}
    </View>
  );
}

function TasksSection({ order }: { order: ServiceOrderDetail }) {
  const canManage = usePermission('tasks.manage');
  const create = useCreateTask();
  const mechanics = useMechanics({ is_active: true });
  const { notifyError } = useFeedback();
  const [title, setTitle] = useState('');
  const [mechanicId, setMechanicId] = useState<string | null>(null);
  const [hours, setHours] = useState('');
  const canAdd = canManage && ['APROVADA', 'EM_EXECUCAO', 'AGUARDANDO_PECAS', 'CONTROLO_QUALIDADE'].includes(order.status);

  const add = async () => {
    if (!mechanicId || !title.trim()) return;
    try {
      await create.mutateAsync({
        service_order: order.id,
        mechanic: mechanicId,
        title: title.trim(),
        estimated_hours: hours ? hours.replace(',', '.') : null,
      });
      setTitle('');
      setHours('');
    } catch (err) {
      notifyError(err);
    }
  };

  return (
    <Card mode="outlined" style={styles.card}>
      <Card.Content style={styles.section}>
        <View style={styles.sectionHead}>
          <Text style={styles.sectionTitle}>Tarefas</Text>
          <Text style={styles.muted}>{Number(order.worked_hours).toLocaleString('pt-PT')} h no total</Text>
        </View>
        {order.tasks.length === 0 ? (
          <Text style={styles.muted}>
            {order.status === 'APROVADA' ? 'Atribua as tarefas aos mecânicos para iniciar a execução.' : 'Sem tarefas.'}
          </Text>
        ) : null}
        {order.tasks.map((t) => (
          <TaskRow key={t.id} task={t} canManage={canManage} onError={notifyError} />
        ))}
        {canAdd ? (
          <View style={styles.newTask}>
            <TextInput dense mode="outlined" label="Nova tarefa" value={title} onChangeText={setTitle} />
            <View style={styles.chips}>
              {(mechanics.data?.results ?? []).map((m) => (
                <Chip key={m.id} compact icon="account-wrench" selected={mechanicId === m.id} showSelectedOverlay onPress={() => setMechanicId(m.id)}>
                  {m.full_name}
                </Chip>
              ))}
              {mechanics.data && mechanics.data.results.length === 0 ? <Text style={styles.muted}>Sem mecânicos activos nesta oficina.</Text> : null}
            </View>
            <View style={styles.inline}>
              <TextInput dense mode="outlined" label="Horas previstas" keyboardType="decimal-pad" value={hours} onChangeText={setHours} style={styles.small} />
              <Button mode="outlined" icon="plus" disabled={!mechanicId || !title.trim() || create.isPending} onPress={() => void add()}>
                Atribuir
              </Button>
            </View>
          </View>
        ) : null}
      </Card.Content>
    </Card>
  );
}

function OrderView({ order }: { order: ServiceOrderDetail }) {
  const router = useRouter();
  const { session } = useAuth();
  const permissions = session?.permissions ?? [];
  const canQuote = usePermission('quotes.manage');
  const canSeeQuotes = usePermission('quotes.view');
  const canReopen = usePermission('service_orders.reopen');
  const canAuthorize = usePermission('service_orders.authorize_exception');
  const createQuote = useCreateQuote();
  const reopen = useReopenOrder();
  const exceptional = useExceptionalStart();
  const [authorizing, setAuthorizing] = useState(false);
  const [exceptionReason, setExceptionReason] = useState('');
  const { notify, notifyError } = useFeedback();
  const [target, setTarget] = useState<OrderStatus | null>(null);
  const [reopening, setReopening] = useState(false);
  const [reopenReason, setReopenReason] = useState('');

  const transitions = order.allowed_transitions.filter((to) => {
    const code = TRANSITION_PERMISSION[to];
    return !code || permissions.includes(code);
  });
  const pendingQuote = order.quotes.find((q) => q.status === 'RASCUNHO' || q.status === 'ENVIADO');
  const headline = orderHeadline(order);
  const closed = ['CONCLUIDA', 'ENTREGUE', 'CANCELADA'].includes(order.status);
  const beforeApproval = ['ABERTA', 'EM_DIAGNOSTICO', 'AGUARDANDO_APROVACAO'].includes(order.status);

  // A mesma consulta da secção Cobrança (partilham a cache).
  const canSeeBilling = usePermission('billing.view');
  const invoices = useInvoices({ service_order: order.id }, canSeeBilling && order.status === 'CONCLUIDA');
  const step = nextStep(order, invoices.data ? (invoices.data.results.find((i) => i.status !== 'ANULADA') ?? null) : undefined);

  const newQuote = async () => {
    try {
      const quote = await createQuote.mutateAsync({ service_order: order.id, items: [] });
      router.push(`/quotes/${quote.id}`);
    } catch (err) {
      notifyError(err);
    }
  };

  return (
    <View style={styles.view}>
      <Card mode="outlined" style={styles.card}>
        <Card.Content style={styles.header}>
          <View style={styles.headerTexts}>
            <Text style={styles.number}>{order.number}</Text>
            <Text style={styles.plate}>{order.vehicle.plate}</Text>
            <Text variant="titleMedium">
              {order.vehicle.make} {order.vehicle.model}
            </Text>
            <Text style={styles.muted}>
              {order.customer.name}
              {order.customer.phone ? ` · ${order.customer.phone}` : ''}
            </Text>
            <Text style={styles.muted}>
              Entrada {formatDate(order.received_at)} · {order.mileage_in.toLocaleString('pt-PT')} km
              {order.mileage_out ? ` · saída ${order.mileage_out.toLocaleString('pt-PT')} km` : ''}
              {order.promised_at ? ` · prometida para ${formatDate(order.promised_at)}` : ''}
              {order.responsible ? ` · responsável ${order.responsible.full_name}` : ''}
            </Text>
            {order.cancel_reason ? <Text style={styles.muted}>Cancelada: {order.cancel_reason}</Text> : null}
          </View>
          <View style={styles.headerRight}>
            <View style={styles.chips}>
              <StatusChip label={order.status_label} tone={ORDER_TONE[order.status]} />
              {order.priority !== 'NORMAL' ? <StatusChip label={order.priority_label} tone={PRIORITY_TONE[order.priority]} /> : null}
            </View>
            <Text style={styles.total}>{formatKz(headline.value)}</Text>
            {headline.pending ? <Text style={styles.muted}>por confirmar</Text> : null}
          </View>
        </Card.Content>
        <Card.Actions style={styles.actions}>
          {order.diagnostic ? (
            <Button icon="clipboard-pulse-outline" onPress={() => router.push(`/diagnostics/${order.diagnostic}`)}>
              Diagnóstico
            </Button>
          ) : null}
          {canQuote && !closed && !pendingQuote ? (
            <Button mode="outlined" icon="file-document-edit-outline" loading={createQuote.isPending} onPress={() => void newQuote()}>
              {order.items.length ? 'Orçamentar trabalho adicional' : 'Criar orçamento'}
            </Button>
          ) : null}
          {transitions.map((to) => (
            <Button
              key={to}
              mode={to === 'CANCELADA' ? 'text' : 'contained'}
              textColor={to === 'CANCELADA' ? colors.error : undefined}
              onPress={() => setTarget(to)}
            >
              {actionLabel(order.status, to)}
            </Button>
          ))}
          {canAuthorize && beforeApproval ? (
            <Button mode="text" icon="shield-alert-outline" onPress={() => setAuthorizing(true)}>
              Autorização excepcional
            </Button>
          ) : null}
          {canReopen && (order.status === 'CONCLUIDA' || order.status === 'ENTREGUE') ? (
            <Button mode="outlined" icon="lock-open-variant-outline" onPress={() => setReopening(true)}>
              Reabrir
            </Button>
          ) : null}
        </Card.Actions>
      </Card>

      {order.exceptional_start_at ? (
        <View style={styles.banner}>
          <Text style={styles.bannerText}>
            Trabalhos autorizados sem orçamento aprovado
            {order.exceptional_start_by ? ` por ${order.exceptional_start_by}` : ''} em {formatDate(order.exceptional_start_at)}:{' '}
            {order.exceptional_start_reason}
          </Text>
        </View>
      ) : null}

      {step ? (
        <View style={styles.step}>
          <View style={styles.grow}>
            <Text style={styles.stepLabel}>Próximo passo · {step.who}</Text>
            <Text style={styles.stepText}>{step.text}</Text>
          </View>
          {canSeeQuotes && beforeApproval && pendingQuote ? (
            <Button compact onPress={() => router.push(`/quotes/${pendingQuote.id}`)}>
              Abrir orçamento
            </Button>
          ) : null}
        </View>
      ) : null}

      <View style={styles.columns}>
        <View style={styles.mainColumn}>
          <ReceptionSection order={order} />
          <QualitySection order={order} />
          <InvoiceSection order={order} />
          <Card mode="outlined" style={styles.card}>
            <Card.Content style={styles.section}>
              <Text style={styles.sectionTitle}>Trabalhos aprovados</Text>
              {order.items.length === 0 ? (
                <Text style={styles.muted}>Ainda sem trabalhos aprovados. Crie um orçamento e confirme-o.</Text>
              ) : (
                <LinesTable lines={order.items} totals={order} />
              )}
              <Text style={styles.fiscal}>Valores congelados na aprovação. Documento interno, não fiscal.</Text>
            </Card.Content>
          </Card>
          <OrderPartsSection order={order} />
          <OrderPartRequests orderId={order.id} />
          <TasksSection order={order} />
        </View>

        <View style={styles.sideColumn}>
          <Card mode="outlined" style={styles.card}>
            <Card.Content style={styles.section}>
              <Text style={styles.sectionTitle}>Orçamentos</Text>
              {order.quotes.length === 0 ? <Text style={styles.muted}>Sem orçamentos.</Text> : null}
              {order.quotes.map((q) => (
                <View key={q.id} style={styles.quoteRow}>
                  <View style={styles.grow}>
                    <Text>{q.number}</Text>
                    <Text style={styles.muted}>{formatKz(q.total)}</Text>
                  </View>
                  <StatusChip label={q.status_label} tone={QUOTE_TONE[q.status]} />
                  {canSeeQuotes ? (
                    <IconButton icon="chevron-right" size={18} accessibilityLabel={`Abrir ${q.number}`} onPress={() => router.push(`/quotes/${q.id}`)} />
                  ) : null}
                </View>
              ))}
            </Card.Content>
          </Card>

          <Card mode="outlined" style={styles.card}>
            <Card.Content style={styles.section}>
              <Text style={styles.sectionTitle}>Histórico</Text>
              {[...order.history].reverse().map((h, index) => (
                <View key={index} style={styles.historyRow}>
                  <View style={styles.dot} />
                  <View style={styles.grow}>
                    <Text>{h.to_label}</Text>
                    <Text style={styles.muted}>
                      {formatDate(h.created_at)}
                      {h.changed_by ? ` · ${h.changed_by}` : ''}
                    </Text>
                    {h.reason ? <Text style={styles.reason}>{h.reason}</Text> : null}
                  </View>
                </View>
              ))}
            </Card.Content>
          </Card>

          {order.customer_notes || order.internal_notes ? (
            <Card mode="outlined" style={styles.card}>
              <Card.Content style={styles.section}>
                <Text style={styles.sectionTitle}>Notas</Text>
                {order.customer_notes ? <Text>Cliente: {order.customer_notes}</Text> : null}
                {order.internal_notes ? <Text style={styles.muted}>Internas: {order.internal_notes}</Text> : null}
              </Card.Content>
            </Card>
          ) : null}
        </View>
      </View>

      <TransitionDialog order={order} to={target} onDismiss={() => setTarget(null)} />
      <Portal>
        <Dialog visible={authorizing} onDismiss={() => setAuthorizing(false)} style={styles.dialog}>
          <Dialog.Title>Autorização excepcional</Dialog.Title>
          <Dialog.Content style={styles.dialogContent}>
            <Text style={styles.muted}>
              A OS passa a Aprovada sem orçamento aprovado pelo cliente, para o Chefe de oficina distribuir as tarefas. O motivo fica
              registado no histórico e na auditoria.
            </Text>
            <TextInput mode="outlined" label="Motivo *" multiline value={exceptionReason} onChangeText={setExceptionReason} />
          </Dialog.Content>
          <Dialog.Actions>
            <Button onPress={() => setAuthorizing(false)}>Voltar</Button>
            <Button
              mode="contained"
              disabled={!exceptionReason.trim() || exceptional.isPending}
              loading={exceptional.isPending}
              onPress={() =>
                exceptional
                  .mutateAsync({ id: order.id, reason: exceptionReason.trim() })
                  .then(() => {
                    notify('Trabalhos autorizados.');
                    setAuthorizing(false);
                    setExceptionReason('');
                  })
                  .catch(notifyError)
              }
            >
              Autorizar
            </Button>
          </Dialog.Actions>
        </Dialog>
        <Dialog visible={reopening} onDismiss={() => setReopening(false)} style={styles.dialog}>
          <Dialog.Title>Reabrir OS</Dialog.Title>
          <Dialog.Content style={styles.dialogContent}>
            <TextInput mode="outlined" label="Motivo" value={reopenReason} onChangeText={setReopenReason} />
          </Dialog.Content>
          <Dialog.Actions>
            <Button onPress={() => setReopening(false)}>Voltar</Button>
            <Button
              mode="contained"
              disabled={!reopenReason.trim() || reopen.isPending}
              onPress={() =>
                reopen
                  .mutateAsync({ id: order.id, reason: reopenReason })
                  .then(() => {
                    notify('OS reaberta.');
                    setReopening(false);
                    setReopenReason('');
                  })
                  .catch(notifyError)
              }
            >
              Reabrir
            </Button>
          </Dialog.Actions>
        </Dialog>
      </Portal>
    </View>
  );
}

export function OrderDetailScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const router = useRouter();
  const order = useOrder(String(id));
  return (
    <Screen>
      <PageHeader
        title="Ordem de serviço"
        subtitle="Estado, trabalhos aprovados, tarefas e histórico."
        actions={
          <Button icon="arrow-left" onPress={() => router.push('/orders')}>
            Ordens de serviço
          </Button>
        }
      />
      <QueryState query={order} loadingMessage="A carregar OS…">
        {(detail) => <OrderView order={detail} />}
      </QueryState>
    </Screen>
  );
}

const styles = StyleSheet.create({
  view: { gap: spacing.md },
  card: { backgroundColor: colors.white },
  header: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.lg, alignItems: 'flex-start' },
  headerTexts: { flex: 1, minWidth: 260, gap: 2 },
  number: { color: colors.textMuted, fontWeight: '600', letterSpacing: 0.5 },
  plate: { fontSize: 24, fontWeight: '700', color: colors.navy900, letterSpacing: 1 },
  headerRight: { alignItems: 'flex-end', gap: spacing.sm },
  total: { fontSize: 24, fontWeight: '700', color: colors.navy900, fontVariant: ['tabular-nums'] },
  actions: { flexWrap: 'wrap', gap: spacing.sm, paddingHorizontal: spacing.md, paddingBottom: spacing.md },
  banner: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: spacing.sm, backgroundColor: statusColors.warning.background, padding: spacing.md, borderRadius: radius.sm },
  step: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: spacing.sm, backgroundColor: statusColors.info.background, padding: spacing.md, borderRadius: radius.sm },
  stepLabel: { color: statusColors.info.text, fontSize: 12 },
  stepText: { color: statusColors.info.text, fontSize: 16, fontWeight: '600' },
  bannerText: { color: statusColors.warning.text, flex: 1, minWidth: 220 },
  columns: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.md, alignItems: 'flex-start' },
  mainColumn: { flexGrow: 2, flexBasis: 520, gap: spacing.md },
  sideColumn: { flexGrow: 1, flexBasis: 300, gap: spacing.md },
  section: { gap: spacing.md },
  sectionHead: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'baseline' },
  sectionTitle: { fontSize: 16, fontWeight: '600', color: colors.navy900 },
  muted: { color: colors.textMuted },
  error: { color: colors.error },
  fiscal: { color: colors.textMuted, fontSize: 12, fontStyle: 'italic' },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.xs, alignItems: 'center' },
  task: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: spacing.sm, borderBottomWidth: 1, borderBottomColor: colors.border, paddingBottom: spacing.sm },
  taskTitle: { fontWeight: '600' },
  newTask: { gap: spacing.sm, borderTopWidth: 1, borderTopColor: colors.border, paddingTop: spacing.md },
  inline: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm, alignItems: 'center' },
  small: { width: 150 },
  grow: { flex: 1, minWidth: 160 },
  quoteRow: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm },
  historyRow: { flexDirection: 'row', gap: spacing.md },
  dot: { width: 10, height: 10, borderRadius: 5, backgroundColor: colors.orange500, marginTop: 5 },
  reason: { color: colors.navy700, fontStyle: 'italic' },
  dialog: { maxWidth: 520, width: '94%', alignSelf: 'center' },
  dialogContent: { gap: spacing.md },
});
