import { useRouter } from 'expo-router';
import { useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { Text } from 'react-native-paper';

import { Searchbar } from '@/components/Searchbar';
import { SegmentedButtons } from '@/components/SegmentedButtons';
import { Button } from '@/components/Button';
import { Cell, DataTable } from '@/components/DataTable';
import { EmptyState } from '@/components/EmptyState';
import { PageHeader } from '@/components/PageHeader';
import { QueryState } from '@/components/QueryState';
import { Screen } from '@/components/Screen';
import { SectionCard } from '@/components/SectionCard';
import { StatusChip } from '@/components/StatusChip';
import { usePermission } from '@/contexts/AuthContext';
import { useFeedback } from '@/contexts/FeedbackContext';
import { useOrders } from '@/features/serviceOrders/queries';
import { useDebounced } from '@/hooks/useDebounced';
import { colors, spacing } from '@/theme/tokens';
import { formatDate, formatDateTime, formatKz } from '@/utils/format';

import { INVOICE_TONE } from './InvoiceDialogs';
import { useCashSummary, useDebts, useInvoices, useIssueInvoice, usePayments } from './queries';

type Tab = 'toInvoice' | 'open' | 'debts' | 'today' | 'all';

function today(): string {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}

/** OS concluídas ainda sem documento de cobrança. */
function ToInvoice({ term }: { term: string }) {
  const router = useRouter();
  const canIssue = usePermission('billing.issue');
  const orders = useOrders({ status: 'CONCLUIDA,ENTREGUE', invoiced: 'false', search: term || undefined });
  const issue = useIssueInvoice();
  const { notify, notifyError } = useFeedback();
  const [busy, setBusy] = useState<string | null>(null);

  const create = async (orderId: string) => {
    setBusy(orderId);
    try {
      const invoice = await issue.mutateAsync({ service_order: orderId });
      notify(`Documento ${invoice.number} emitido.`);
    } catch (err) {
      notifyError(err);
    } finally {
      setBusy(null);
    }
  };

  return (
    <QueryState query={orders} loadingMessage="A carregar OS concluídas…">
      {(page) => {
        const rows = page.results.filter((o) => Number(o.total) > 0);
        return rows.length === 0 ? (
          <EmptyState icon="file-document-outline" title="Nada por facturar" description="As OS concluídas com valor a cobrar aparecem aqui." />
        ) : (
          <SectionCard title="Por facturar" icon="file-document-outline" tag={rows.length} flush>
            <DataTable
              rows={rows}
              rowKey={(o) => o.id}
              onRowPress={(o) => router.push(`/orders/${o.id}`)}
              columns={[
                { key: 'number', title: 'OS', minWidth: 150, render: (o) => <Cell id sub={o.completed_at ? `Concluída ${formatDate(o.completed_at)}` : undefined}>{o.number}</Cell> },
                { key: 'customer', title: 'Cliente', flex: 1.5, minWidth: 180, render: (o) => <Cell strong sub={o.vehicle.plate}>{o.customer.name}</Cell> },
                { key: 'total', title: 'Valor', align: 'right', minWidth: 130, render: (o) => <Cell strong>{formatKz(o.total)}</Cell> },
                {
                  key: 'issue',
                  title: '',
                  align: 'right',
                  minWidth: 150,
                  interactive: true,
                  render: (o) =>
                    canIssue ? (
                      <Button mode="contained" compact icon="file-document-outline" loading={busy === o.id} disabled={busy !== null} onPress={() => void create(o.id)}>
                        Emitir
                      </Button>
                    ) : null,
                },
              ]}
            />
          </SectionCard>
        );
      }}
    </QueryState>
  );
}

function Invoices({ term, status }: { term: string; status?: string }) {
  const router = useRouter();
  const invoices = useInvoices({ status, search: term || undefined });
  return (
    <QueryState query={invoices} loadingMessage="A carregar documentos…">
      {(page) =>
        page.results.length === 0 ? (
          <EmptyState icon="cash-register" title={status ? 'Nada por cobrar' : 'Sem documentos'} description="Os documentos de cobrança emitidos aparecem aqui." />
        ) : (
          <SectionCard title={status ? 'Por cobrar' : 'Documentos de cobrança'} icon="cash-register" tag={page.count} flush>
            <DataTable
              rows={page.results}
              rowKey={(i) => i.id}
              onRowPress={(i) => router.push(`/orders/${i.service_order}`)}
              total={page.count}
              columns={[
                { key: 'number', title: 'Documento', minWidth: 160, render: (i) => <Cell id sub={formatDate(i.created_at)}>{i.number}</Cell> },
                { key: 'customer', title: 'Cliente', flex: 1.5, minWidth: 180, render: (i) => <Cell strong sub={`${i.vehicle_plate} · OS ${i.service_order_number}`}>{i.customer_name}</Cell> },
                { key: 'fiscal', title: 'Factura fiscal', minWidth: 130, render: (i) => <Cell>{i.fiscal_number || '—'}</Cell> },
                { key: 'total', title: 'Total', align: 'right', minWidth: 120, render: (i) => <Cell>{formatKz(i.total)}</Cell> },
                { key: 'balance', title: 'Em dívida', align: 'right', minWidth: 120, render: (i) => <Cell strong>{Number(i.balance) && i.status !== 'ANULADA' ? formatKz(i.balance) : '—'}</Cell> },
                {
                  key: 'status',
                  title: 'Estado',
                  minWidth: 150,
                  render: (i) => (
                    <View style={styles.chips}>
                      <StatusChip label={i.status_label} tone={INVOICE_TONE[i.status]} />
                      {i.credit_authorized && i.status !== 'PAGA' && i.status !== 'ANULADA' ? <Text style={styles.small}>a crédito</Text> : null}
                    </View>
                  ),
                },
              ]}
            />
          </SectionCard>
        )
      }
    </QueryState>
  );
}

function Debts() {
  const debts = useDebts();
  return (
    <QueryState query={debts} loadingMessage="A carregar dívidas…">
      {(rows) =>
        rows.length === 0 ? (
          <EmptyState icon="check-circle-outline" title="Sem dívidas" description="Nenhum cliente com saldo por pagar." />
        ) : (
          <SectionCard title="Dívidas por cliente" icon="account-cash-outline" tag={formatKz(rows.reduce((s, r) => s + Number(r.balance), 0))} flush>
            <DataTable
              rows={rows}
              rowKey={(d) => d.customer_id}
              columns={[
                { key: 'customer', title: 'Cliente', flex: 2, minWidth: 200, render: (d) => <Cell strong>{d.customer_name}</Cell> },
                { key: 'count', title: 'Documentos', align: 'right', minWidth: 110, render: (d) => <Cell sub={d.overdue ? `${d.overdue} vencido(s)` : undefined}>{d.invoices}</Cell> },
                { key: 'total', title: 'Total', align: 'right', minWidth: 120, render: (d) => <Cell>{formatKz(d.total)}</Cell> },
                { key: 'balance', title: 'Em dívida', align: 'right', minWidth: 130, render: (d) => <Cell strong>{formatKz(d.balance)}</Cell> },
              ]}
            />
          </SectionCard>
        )
      }
    </QueryState>
  );
}

function Today() {
  const router = useRouter();
  const date = today();
  const summary = useCashSummary(date);
  const payments = usePayments({ date });
  return (
    <View style={styles.stack}>
      <QueryState query={summary} loadingMessage="A calcular o caixa…">
        {(s) => (
          <SectionCard title={`Caixa de ${formatDate(s.date)}`} icon="cash-register">
            <View style={styles.summary}>
              {s.methods.map((m) => (
                <View key={m.method} style={styles.method}>
                  <Text style={styles.small}>
                    {m.method_label} ({m.count})
                  </Text>
                  <Text style={styles.value}>{formatKz(m.net)}</Text>
                  {Number(m.reversed) ? <Text style={styles.danger}>estornos −{formatKz(m.reversed)}</Text> : null}
                </View>
              ))}
              <View style={styles.method}>
                <Text style={styles.small}>Total líquido</Text>
                <Text style={styles.big}>{formatKz(s.net)}</Text>
              </View>
            </View>
          </SectionCard>
        )}
      </QueryState>
      <QueryState query={payments} loadingMessage="A carregar recebimentos…">
        {(page) =>
          page.results.length === 0 ? (
            <EmptyState icon="cash" title="Sem recebimentos hoje" description="Os pagamentos recebidos hoje aparecem aqui." />
          ) : (
            <SectionCard title="Recebimentos de hoje" icon="cash" tag={page.count} flush>
              <DataTable
                rows={page.results}
                rowKey={(p) => p.id}
                onRowPress={(p) => router.push(`/recibo/${p.id}`)}
                columns={[
                  { key: 'number', title: 'Recibo', minWidth: 160, render: (p) => <Cell id sub={formatDateTime(p.received_at)}>{p.number}</Cell> },
                  { key: 'customer', title: 'Cliente', flex: 1.5, minWidth: 180, render: (p) => <Cell strong sub={`${p.invoice_number} · OS ${p.service_order_number}`}>{p.customer_name}</Cell> },
                  { key: 'method', title: 'Meio', minWidth: 130, render: (p) => <Cell sub={p.reference || undefined}>{p.method_label}</Cell> },
                  { key: 'by', title: 'Recebido por', minWidth: 140, render: (p) => <Cell>{p.received_by ?? '—'}</Cell> },
                  {
                    key: 'amount',
                    title: 'Valor',
                    align: 'right',
                    minWidth: 130,
                    render: (p) => <Cell strong sub={p.reversed_at ? 'Estornado' : undefined}>{formatKz(p.amount)}</Cell>,
                  },
                ]}
              />
            </SectionCard>
          )
        }
      </QueryState>
    </View>
  );
}

/** Caixa: emitir documentos, receber pagamentos, dívidas e fecho do dia. */
export function CashScreen() {
  const canIssue = usePermission('billing.issue');
  const [tab, setTab] = useState<Tab>(canIssue ? 'toInvoice' : 'open');
  const [search, setSearch] = useState('');
  const term = useDebounced(search.trim());
  const searchable = tab === 'toInvoice' || tab === 'open' || tab === 'all';

  return (
    <Screen>
      <PageHeader title="Caixa" subtitle="Documentos de cobrança internos, pagamentos, recibos e dívidas. A factura fiscal sai do software certificado." />
      <SegmentedButtons
        value={tab}
        onValueChange={(v) => setTab(v as Tab)}
        buttons={[
          { value: 'toInvoice', label: 'Por facturar' },
          { value: 'open', label: 'Por cobrar' },
          { value: 'debts', label: 'Dívidas' },
          { value: 'today', label: 'Hoje' },
          { value: 'all', label: 'Todos' },
        ]}
      />
      {searchable ? <Searchbar placeholder="Documento, cliente, matrícula ou OS" value={search} onChangeText={setSearch} /> : null}
      {tab === 'toInvoice' ? <ToInvoice term={term} /> : null}
      {tab === 'open' ? <Invoices term={term} status="EMITIDA,PARCIAL" /> : null}
      {tab === 'all' ? <Invoices term={term} /> : null}
      {tab === 'debts' ? <Debts /> : null}
      {tab === 'today' ? <Today /> : null}
    </Screen>
  );
}

const styles = StyleSheet.create({
  stack: { gap: spacing.md },
  chips: { gap: 2 },
  summary: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.xl },
  method: { gap: 2 },
  value: { fontSize: 16 },
  big: { fontSize: 20, fontWeight: '700' },
  small: { fontSize: 12, color: colors.textMuted },
  danger: { fontSize: 11, color: colors.error },
});
