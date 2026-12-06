import { useRouter } from 'expo-router';
import { useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { Text } from 'react-native-paper';

import { Button } from '@/components/Button';
import { SectionCard } from '@/components/SectionCard';
import { StatusChip } from '@/components/StatusChip';
import { usePermission } from '@/contexts/AuthContext';
import { useFeedback } from '@/contexts/FeedbackContext';
import { getErrorMessage } from '@/services/api/errors';
import { colors, spacing } from '@/theme/tokens';
import type { InvoiceDetail, Payment, ServiceOrderDetail } from '@/types/api';
import { formatDate, formatDateTime, formatKz } from '@/utils/format';

import { INVOICE_TONE, PaymentDialog, TextPromptDialog } from './InvoiceDialogs';
import { useInvoice, useInvoiceAction, useInvoices, useIssueInvoice, useReversePayment } from './queries';

type Prompt = 'fiscal' | 'credit' | 'cancel' | { reverse: Payment } | null;

function Amount({ label, value, strong }: { label: string; value: string; strong?: boolean }) {
  return (
    <View style={styles.amount}>
      <Text style={styles.muted}>{label}</Text>
      <Text style={strong ? styles.big : styles.value}>{formatKz(value)}</Text>
    </View>
  );
}

function PaymentRow({ payment, canReverse, onReverse }: { payment: Payment; canReverse: boolean; onReverse: () => void }) {
  const router = useRouter();
  const reversed = payment.reversed_at !== null;
  return (
    <View style={styles.payment}>
      <View style={styles.grow}>
        <Text style={reversed ? styles.struck : styles.strong}>
          {payment.number} · {formatKz(payment.amount)} · {payment.method_label}
          {payment.reference ? ` (${payment.reference})` : ''}
        </Text>
        <Text style={styles.small}>
          {formatDateTime(payment.received_at)}
          {payment.received_by ? ` · ${payment.received_by}` : ''}
        </Text>
        {reversed ? (
          <Text style={styles.danger}>
            Estornado {formatDateTime(payment.reversed_at)}
            {payment.reversed_by ? ` por ${payment.reversed_by}` : ''}: {payment.reversal_reason}
          </Text>
        ) : null}
      </View>
      <Button compact icon="printer" onPress={() => router.push(`/recibo/${payment.id}`)}>
        Recibo
      </Button>
      {!reversed && canReverse ? (
        <Button compact icon="undo" textColor={colors.error} onPress={onReverse}>
          Estornar
        </Button>
      ) : null}
    </View>
  );
}

function InvoiceBody({ invoice }: { invoice: InvoiceDetail }) {
  const router = useRouter();
  const canIssue = usePermission('billing.issue');
  const canReceive = usePermission('billing.receive');
  const canCredit = usePermission('billing.credit');
  const canCancel = usePermission('billing.cancel');
  const canReverse = usePermission('billing.reverse');
  const act = useInvoiceAction();
  const reverse = useReversePayment();
  const { notify } = useFeedback();
  const [paying, setPaying] = useState(false);
  const [prompt, setPrompt] = useState<Prompt>(null);
  const [error, setError] = useState<string | null>(null);
  const open = invoice.status === 'EMITIDA' || invoice.status === 'PARCIAL';
  const cancelled = invoice.status === 'ANULADA';

  const close = () => {
    setPrompt(null);
    setError(null);
  };

  const confirm = async (text: string) => {
    setError(null);
    try {
      if (prompt === 'fiscal') {
        await act.mutateAsync({ id: invoice.id, action: 'fiscal-number', body: { fiscal_number: text } });
        notify('N.º da factura fiscal registado.');
      } else if (prompt === 'credit') {
        await act.mutateAsync({ id: invoice.id, action: 'credit', body: { reason: text } });
        notify('Entrega a crédito autorizada.');
      } else if (prompt === 'cancel') {
        await act.mutateAsync({ id: invoice.id, action: 'cancel', body: { reason: text } });
        notify(`Documento ${invoice.number} anulado.`);
      } else if (prompt && 'reverse' in prompt) {
        await reverse.mutateAsync({ id: prompt.reverse.id, reason: text });
        notify(`Pagamento ${prompt.reverse.number} estornado.`);
      }
      close();
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  const dialog =
    prompt === 'fiscal'
      ? { title: 'Factura fiscal', label: 'N.º da factura no software certificado', initial: invoice.fiscal_number, required: false, confirmLabel: 'Guardar' }
      : prompt === 'credit'
        ? {
            title: 'Autorizar entrega a crédito',
            message: `O veículo pode ser entregue com ${formatKz(invoice.balance)} em dívida.`,
            label: 'Motivo *',
            confirmLabel: 'Autorizar',
          }
        : prompt === 'cancel'
          ? {
              title: `Anular ${invoice.number}`,
              message: 'O documento fica no histórico, anulado. Depois pode emitir um novo (rectificação).',
              label: 'Motivo da anulação *',
              confirmLabel: 'Anular',
              danger: true,
            }
          : prompt
            ? {
                title: `Estornar ${prompt.reverse.number}`,
                message: `${formatKz(prompt.reverse.amount)} voltam a ficar em dívida. O recibo fica, marcado como estornado.`,
                label: 'Motivo do estorno *',
                confirmLabel: 'Estornar',
                danger: true,
              }
            : null;

  return (
    <View style={styles.body}>
      <View style={styles.row}>
        <Text style={styles.number}>{invoice.number}</Text>
        <StatusChip label={invoice.status_label} tone={INVOICE_TONE[invoice.status]} />
        {invoice.credit_authorized && open ? <StatusChip label="Entrega a crédito autorizada" tone="info" /> : null}
        <Text style={styles.muted}>
          Emitido {formatDate(invoice.created_at)}
          {invoice.issued_by ? ` por ${invoice.issued_by}` : ''}
          {invoice.replaces_number ? ` · substitui ${invoice.replaces_number}` : ''}
        </Text>
      </View>
      <View style={styles.amounts}>
        <Amount label="Total" value={invoice.total} strong />
        <Amount label="Pago" value={invoice.paid_amount} />
        <Amount label="Em dívida" value={invoice.balance} strong={Number(invoice.balance) > 0} />
      </View>
      <Text style={styles.small}>
        Documento interno, não fiscal.{' '}
        {invoice.fiscal_number ? `Factura fiscal n.º ${invoice.fiscal_number}.` : 'Falta o n.º da factura emitida no software certificado.'}
      </Text>
      {invoice.credit_reason ? (
        <Text style={styles.small}>
          Crédito: {invoice.credit_reason}
          {invoice.credit_authorized_by ? ` (${invoice.credit_authorized_by})` : ''}
          {invoice.due_date ? ` · vence ${formatDate(invoice.due_date)}` : ''}
        </Text>
      ) : null}
      {cancelled ? (
        <Text style={styles.danger}>
          Anulado {formatDateTime(invoice.cancelled_at)}
          {invoice.cancelled_by ? ` por ${invoice.cancelled_by}` : ''}: {invoice.cancel_reason}
        </Text>
      ) : null}
      <View style={styles.row}>
        {open && canReceive ? (
          <Button mode="contained" icon="cash" onPress={() => setPaying(true)}>
            Receber pagamento
          </Button>
        ) : null}
        <Button mode="outlined" icon="printer" onPress={() => router.push(`/documento/${invoice.id}`)}>
          Imprimir documento
        </Button>
        {!cancelled && canIssue ? (
          <Button mode="outlined" icon="file-certificate-outline" onPress={() => setPrompt('fiscal')}>
            {invoice.fiscal_number ? 'Alterar n.º fiscal' : 'N.º da factura fiscal'}
          </Button>
        ) : null}
        {open && canCredit && !invoice.credit_authorized ? (
          <Button mode="outlined" icon="handshake-outline" onPress={() => setPrompt('credit')}>
            Autorizar entrega a crédito
          </Button>
        ) : null}
        {!cancelled && canCancel ? (
          <Button mode="outlined" icon="cancel" textColor={colors.error} onPress={() => setPrompt('cancel')}>
            Anular
          </Button>
        ) : null}
      </View>
      {invoice.payments.length > 0 ? (
        <View style={styles.payments}>
          <Text style={styles.label}>Pagamentos</Text>
          {invoice.payments.map((p) => (
            <PaymentRow key={p.id} payment={p} canReverse={canReverse} onReverse={() => setPrompt({ reverse: p })} />
          ))}
        </View>
      ) : null}
      <PaymentDialog invoice={invoice} visible={paying} onDismiss={() => setPaying(false)} />
      {dialog ? (
        <TextPromptDialog
          visible
          {...dialog}
          loading={act.isPending || reverse.isPending}
          error={error}
          onConfirm={(text) => void confirm(text)}
          onDismiss={close}
        />
      ) : null}
    </View>
  );
}

function ActiveInvoice({ id }: { id: string }) {
  const invoice = useInvoice(id);
  if (invoice.isLoading) return <Text style={styles.muted}>A carregar o documento…</Text>;
  if (invoice.error) return <Text style={styles.danger}>{getErrorMessage(invoice.error)}</Text>;
  return invoice.data ? <InvoiceBody invoice={invoice.data} /> : null;
}

/** Cobrança da OS: documento interno, pagamentos e recibos. */
export function InvoiceSection({ order }: { order: ServiceOrderDetail }) {
  const canView = usePermission('billing.view');
  const canIssue = usePermission('billing.issue');
  const billable = order.status === 'CONCLUIDA' || order.status === 'ENTREGUE';
  const invoices = useInvoices({ service_order: order.id }, canView && billable);
  const issue = useIssueInvoice();
  const { notify, notifyError } = useFeedback();
  if (!canView || !billable) return null;

  const all = invoices.data?.results ?? [];
  const active = all.find((i) => i.status !== 'ANULADA');
  const cancelled = all.filter((i) => i.status === 'ANULADA');
  const free = Number(order.total) <= 0;

  const create = async () => {
    try {
      const invoice = await issue.mutateAsync({ service_order: order.id });
      notify(`Documento ${invoice.number} emitido.`);
    } catch (err) {
      notifyError(err);
    }
  };

  return (
    <SectionCard
      title="Cobrança"
      icon="cash-register"
      tag={active ? active.status_label : free ? undefined : invoices.data ? 'Por emitir' : undefined}
    >
      <View style={styles.body}>
        {invoices.isLoading ? <Text style={styles.muted}>A carregar…</Text> : null}
        {active ? <ActiveInvoice id={active.id} /> : null}
        {invoices.data && !active ? (
          free ? (
            <Text style={styles.muted}>OS sem valor a cobrar: o veículo pode ser entregue sem documento.</Text>
          ) : (
            <View style={styles.row}>
              <Text style={styles.grow}>
                {formatKz(order.total)} por cobrar. Emita o documento de cobrança para receber o pagamento; a entrega do veículo exige-o pago.
              </Text>
              {canIssue ? (
                <Button mode="contained" icon="file-document-outline" loading={issue.isPending} disabled={issue.isPending} onPress={() => void create()}>
                  Emitir documento
                </Button>
              ) : null}
            </View>
          )
        ) : null}
        {cancelled.map((i) => (
          <Text key={i.id} style={styles.small}>
            {i.number} anulado · {formatKz(i.total)}
          </Text>
        ))}
      </View>
    </SectionCard>
  );
}

const styles = StyleSheet.create({
  body: { gap: spacing.md },
  row: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: spacing.sm },
  amounts: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.xl },
  amount: { gap: 2 },
  value: { fontSize: 16 },
  big: { fontSize: 18, fontWeight: '700' },
  number: { fontSize: 16, fontWeight: '700' },
  payments: { gap: spacing.sm, borderTopWidth: 1, borderTopColor: colors.border, paddingTop: spacing.sm },
  payment: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: spacing.sm },
  label: { fontSize: 12, fontWeight: '700', color: colors.textMuted, textTransform: 'uppercase' },
  grow: { flexGrow: 1, flexBasis: 240 },
  strong: { fontWeight: '600' },
  struck: { fontWeight: '600', textDecorationLine: 'line-through', color: colors.textMuted },
  muted: { color: colors.textMuted },
  small: { fontSize: 12, color: colors.textMuted },
  danger: { color: colors.error, fontSize: 12 },
});
