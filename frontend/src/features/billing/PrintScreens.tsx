import { Redirect, useLocalSearchParams, useRouter } from 'expo-router';
import type { ReactNode } from 'react';
import { Platform, ScrollView, StyleSheet, View } from 'react-native';
import { Text } from 'react-native-paper';

import { Button } from '@/components/Button';
import { FullScreenLoading } from '@/components/FullScreenLoading';
import { NoAccess } from '@/components/NoAccess';
import { QueryState } from '@/components/QueryState';
import { useAuth } from '@/contexts/AuthContext';
import { PRINT_PAGE_ID, usePrinting } from '@/features/serviceOrders/ReceptionSheetScreen';
import { colors, spacing } from '@/theme/tokens';
import type { InvoiceDetail, Payment } from '@/types/api';
import { formatDate, formatDateTime, formatKz, formatQty } from '@/utils/format';

import { useInvoice, usePayment } from './queries';

const NOT_FISCAL = 'Documento interno, não fiscal. A factura é emitida no software de facturação certificado da oficina.';

/** Moldura de impressão: fora da estrutura com menu, para sair limpa no papel. */
export function PrintFrame({ back, permission, children }: { back: string; permission: string; children: ReactNode }) {
  const router = useRouter();
  const { status, session } = useAuth();
  const printing = usePrinting();
  if (status === 'loading') return <FullScreenLoading />;
  if (status !== 'signedIn') return <Redirect href="/login" />;
  if (!session?.permissions.includes(permission)) return <NoAccess />;
  return (
    <ScrollView style={styles.screen} contentContainerStyle={styles.content}>
      {!printing ? (
        <View style={styles.toolbar}>
          <Button mode="outlined" icon="arrow-left" onPress={() => (router.canGoBack() ? router.back() : router.replace(back as never))}>
            Voltar
          </Button>
          <Button mode="contained" icon="printer" onPress={() => Platform.OS === 'web' && window.print()}>
            Imprimir
          </Button>
        </View>
      ) : null}
      <View nativeID={PRINT_PAGE_ID} style={styles.page}>
        {children}
      </View>
    </ScrollView>
  );
}

function Header({ invoice, title, number, date }: { invoice: InvoiceDetail; title: string; number: string; date: string }) {
  return (
    <View style={styles.header}>
      <View style={styles.grow}>
        <Text style={styles.company}>{invoice.issuer_name}</Text>
        <Text style={styles.small}>
          {invoice.issuer_address}
          {invoice.issuer_nif ? ` · NIF ${invoice.issuer_nif}` : ''}
        </Text>
      </View>
      <View style={styles.headerRight}>
        <Text style={styles.title}>{title}</Text>
        <Text style={styles.number}>{number}</Text>
        <Text style={styles.small}>{formatDateTime(date)}</Text>
      </View>
    </View>
  );
}

function Customer({ invoice }: { invoice: InvoiceDetail }) {
  return (
    <View style={styles.columns}>
      <View style={styles.block}>
        <Text style={styles.blockTitle}>Cliente</Text>
        <Text style={styles.strong}>{invoice.customer_name}</Text>
        {invoice.customer_nif ? <Text style={styles.small}>NIF {invoice.customer_nif}</Text> : null}
        {invoice.customer_address ? <Text style={styles.small}>{invoice.customer_address}</Text> : null}
      </View>
      <View style={styles.block}>
        <Text style={styles.blockTitle}>Veículo / OS</Text>
        <Text style={styles.strong}>
          {invoice.vehicle_plate} {invoice.vehicle_description}
        </Text>
        <Text style={styles.small}>OS {invoice.service_order_number}</Text>
        {invoice.fiscal_number ? <Text style={styles.small}>Factura fiscal n.º {invoice.fiscal_number}</Text> : null}
      </View>
    </View>
  );
}

function TotalRow({ label, value, strong }: { label: string; value: string; strong?: boolean }) {
  return (
    <View style={styles.totalRow}>
      <Text style={strong ? styles.strong : styles.small}>{label}</Text>
      <Text style={strong ? styles.totalStrong : undefined}>{formatKz(value)}</Text>
    </View>
  );
}

function InvoiceSheet({ invoice }: { invoice: InvoiceDetail }) {
  const valid = invoice.payments.filter((p) => !p.reversed_at);
  return (
    <View style={styles.page}>
      <Header invoice={invoice} title="Documento de cobrança" number={invoice.number} date={invoice.created_at} />
      {invoice.status === 'ANULADA' ? <Text style={styles.cancelled}>ANULADO: {invoice.cancel_reason}</Text> : null}
      <Customer invoice={invoice} />
      <View role="table" style={styles.table}>
        <View role="row" style={[styles.tr, styles.th]}>
          <Text style={[styles.cDesc, styles.thText]}>Descrição</Text>
          <Text style={[styles.cNum, styles.thText]}>Qtd.</Text>
          <Text style={[styles.cMoney, styles.thText]}>Preço</Text>
          <Text style={[styles.cNum, styles.thText]}>IVA</Text>
          <Text style={[styles.cMoney, styles.thText]}>Total</Text>
        </View>
        {invoice.lines.map((line) => (
          <View key={line.id} role="row" style={styles.tr}>
            <Text style={styles.cDesc}>
              {line.description}
              {Number(line.discount) ? ` (desconto ${formatKz(line.discount)})` : ''}
            </Text>
            <Text style={styles.cNum}>{formatQty(line.quantity)}</Text>
            <Text style={styles.cMoney}>{formatKz(line.unit_price)}</Text>
            <Text style={styles.cNum}>{Number(line.tax_rate)}%</Text>
            <Text style={styles.cMoney}>{formatKz(line.line_total)}</Text>
          </View>
        ))}
      </View>
      <View style={styles.totals}>
        <TotalRow label="Base" value={invoice.subtotal} />
        {Number(invoice.discount_total) ? <TotalRow label="Descontos" value={invoice.discount_total} /> : null}
        <TotalRow label="IVA" value={invoice.tax_total} />
        <TotalRow label="Total" value={invoice.total} strong />
        <TotalRow label="Pago" value={invoice.paid_amount} />
        <TotalRow label="Em dívida" value={invoice.balance} strong />
      </View>
      {valid.length ? (
        <View style={styles.block}>
          <Text style={styles.blockTitle}>Pagamentos</Text>
          {valid.map((p) => (
            <Text key={p.id} style={styles.small}>
              {p.number} · {formatDateTime(p.received_at)} · {p.method_label} · {formatKz(p.amount)}
            </Text>
          ))}
        </View>
      ) : null}
      {invoice.due_date ? <Text style={styles.small}>Vencimento: {formatDate(invoice.due_date)}</Text> : null}
      {invoice.notes ? <Text style={styles.small}>{invoice.notes}</Text> : null}
      <Text style={styles.notice}>{NOT_FISCAL}</Text>
    </View>
  );
}

function ReceiptSheet({ payment, invoice }: { payment: Payment; invoice: InvoiceDetail }) {
  return (
    <View style={styles.page}>
      <Header invoice={invoice} title="Recibo" number={payment.number} date={payment.received_at} />
      {payment.reversed_at ? <Text style={styles.cancelled}>ESTORNADO: {payment.reversal_reason}</Text> : null}
      <Customer invoice={invoice} />
      <View style={styles.block}>
        <Text>
          Recebemos de <Text style={styles.strong}>{invoice.customer_name}</Text> a quantia de{' '}
          <Text style={styles.strong}>{formatKz(payment.amount)}</Text> por {payment.method_label.toLowerCase()}
          {payment.reference ? ` (ref. ${payment.reference})` : ''}, referente ao documento {invoice.number}.
        </Text>
      </View>
      <View style={styles.totals}>
        <TotalRow label="Total do documento" value={invoice.total} />
        <TotalRow label="Pago até hoje" value={invoice.paid_amount} />
        <TotalRow label="Em dívida" value={invoice.balance} strong />
      </View>
      <View style={styles.signatures}>
        <View style={styles.signature}>
          <View style={styles.signatureLine} />
          <Text style={styles.small}>{payment.received_by ?? 'O caixa'}</Text>
        </View>
      </View>
      <Text style={styles.notice}>{NOT_FISCAL}</Text>
    </View>
  );
}

export function InvoicePrintScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const invoice = useInvoice(id ?? '');
  return (
    <PrintFrame back="/caixa" permission="billing.view">
      <QueryState query={invoice} loadingMessage="A preparar o documento…">
        {(data) => <InvoiceSheet invoice={data} />}
      </QueryState>
    </PrintFrame>
  );
}

function ReceiptWithInvoice({ payment }: { payment: Payment }) {
  const invoice = useInvoice(payment.invoice);
  return (
    <QueryState query={invoice} loadingMessage="A preparar o recibo…">
      {(data) => <ReceiptSheet payment={payment} invoice={data} />}
    </QueryState>
  );
}

export function ReceiptPrintScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const payment = usePayment(id ?? '');
  return (
    <PrintFrame back="/caixa" permission="billing.view">
      <QueryState query={payment} loadingMessage="A preparar o recibo…">
        {(data) => <ReceiptWithInvoice payment={data} />}
      </QueryState>
    </PrintFrame>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.white },
  content: { padding: spacing.lg, alignItems: 'center' },
  toolbar: { flexDirection: 'row', gap: spacing.sm, justifyContent: 'flex-end', width: '100%', maxWidth: 800, marginBottom: spacing.md },
  page: { width: '100%', maxWidth: 800, gap: spacing.md },
  header: { flexDirection: 'row', gap: spacing.md, borderBottomWidth: 2, borderBottomColor: colors.navy, paddingBottom: spacing.sm },
  headerRight: { alignItems: 'flex-end' },
  company: { fontSize: 18, fontWeight: '700', color: colors.navy },
  title: { fontSize: 16, fontWeight: '700', textTransform: 'uppercase', letterSpacing: 1 },
  number: { fontSize: 20, fontWeight: '700' },
  small: { fontSize: 11, color: colors.textMuted },
  strong: { fontWeight: '700' },
  columns: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.md },
  block: { flexGrow: 1, flexBasis: 300, gap: 4, borderWidth: 1, borderColor: colors.border, borderRadius: 4, padding: spacing.sm },
  blockTitle: { fontSize: 11, fontWeight: '700', textTransform: 'uppercase', color: colors.navy, letterSpacing: 0.5 },
  table: { borderWidth: 1, borderColor: colors.border, borderRadius: 4 },
  tr: { flexDirection: 'row', gap: spacing.sm, paddingHorizontal: spacing.sm, paddingVertical: 6, borderBottomWidth: 1, borderBottomColor: colors.border },
  th: { backgroundColor: colors.gray100 },
  thText: { fontSize: 11, fontWeight: '700', textTransform: 'uppercase' },
  cDesc: { flex: 3 },
  cNum: { width: 50, textAlign: 'right' },
  cMoney: { width: 110, textAlign: 'right' },
  totals: { alignSelf: 'flex-end', minWidth: 280, gap: 4 },
  totalRow: { flexDirection: 'row', justifyContent: 'space-between', gap: spacing.lg },
  totalStrong: { fontWeight: '700', fontSize: 16 },
  cancelled: { color: colors.error, fontWeight: '700', fontSize: 16 },
  notice: { fontSize: 11, color: colors.textMuted, fontStyle: 'italic', borderTopWidth: 1, borderTopColor: colors.border, paddingTop: spacing.sm },
  signatures: { flexDirection: 'row', justifyContent: 'flex-end', marginTop: spacing.xl },
  signature: { width: 260, gap: 4 },
  signatureLine: { borderBottomWidth: 1, borderBottomColor: colors.text, height: 40 },
  grow: { flex: 1 },
});
