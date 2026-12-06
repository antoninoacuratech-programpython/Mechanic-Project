import { useMemo, useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { SegmentedButtons, Text } from 'react-native-paper';

import { Cell, DataTable } from '@/components/DataTable';
import { EmptyState } from '@/components/EmptyState';
import { PageHeader } from '@/components/PageHeader';
import { QueryState } from '@/components/QueryState';
import { Screen } from '@/components/Screen';
import { SectionCard } from '@/components/SectionCard';
import { StatCard } from '@/components/StatCard';
import { useAuth } from '@/contexts/AuthContext';
import type { Period } from '@/services/api/reports';
import { colors, spacing } from '@/theme/tokens';
import type { PanelStat, StatTone } from '@/types/api';
import { formatDate, formatKz, formatQty } from '@/utils/format';

import { useReport } from './queries';

type Kind = 'orders' | 'financial' | 'productivity' | 'inventory';
type Preset = 'month' | 'last' | '30d' | 'year';

const KINDS: { value: Kind; label: string; permission: string }[] = [
  { value: 'orders', label: 'Serviços', permission: 'reports.orders' },
  { value: 'financial', label: 'Financeiro', permission: 'reports.financial' },
  { value: 'productivity', label: 'Produtividade', permission: 'reports.productivity' },
  { value: 'inventory', label: 'Armazém', permission: 'reports.inventory' },
];

function iso(d: Date): string {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}

export function periodFor(preset: Preset, today = new Date()): Period {
  const y = today.getFullYear();
  const m = today.getMonth();
  switch (preset) {
    case 'last':
      return { from: iso(new Date(y, m - 1, 1)), to: iso(new Date(y, m, 0)) };
    case '30d':
      return { from: iso(new Date(y, m, today.getDate() - 29)), to: iso(today) };
    case 'year':
      return { from: iso(new Date(y, 0, 1)), to: iso(today) };
    default:
      return { from: iso(new Date(y, m, 1)), to: iso(today) };
  }
}

function stat(key: string, label: string, value: string | number, tone: StatTone = 'neutral', money = false, hint?: string): PanelStat {
  return { key, label, value: Number(value), kind: money ? 'money' : 'count', tone, hint };
}

function Stats({ stats }: { stats: PanelStat[] }) {
  return (
    <View style={styles.stats}>
      {stats.map((s) => (
        <StatCard key={s.key} stat={s} />
      ))}
    </View>
  );
}

function OrdersReportView({ period }: { period: Period }) {
  const report = useReport('orders', period);
  return (
    <QueryState query={report} loadingMessage="A calcular…">
      {(r) => (
        <View style={styles.stack}>
          <Stats
            stats={[
              stat('orders_opened', 'OS abertas', r.opened, 'info'),
              stat('orders_completed_month', 'OS concluídas', r.completed, 'success'),
              stat('deliveries_month', 'Veículos entregues', r.delivered, 'success'),
              stat('delivered_month_total', 'Valor entregue', r.delivered_total, 'success', true),
              stat('orders_cancelled', 'OS canceladas', r.cancelled, r.cancelled ? 'danger' : 'neutral'),
              stat(
                'orders_pending',
                'Dias até concluir (média)',
                r.average_days_to_complete ?? 0,
                'neutral',
                false,
                r.average_days_to_complete === null ? 'Sem OS concluídas no período' : undefined,
              ),
              stat('quotes_approved', 'Orçamentos aprovados', r.quotes_approved, 'success', false, r.quote_approval_rate !== null ? `${r.quote_approval_rate}% dos decididos` : undefined),
              stat('quotes_rejected', 'Orçamentos rejeitados', r.quotes_rejected, r.quotes_rejected ? 'warning' : 'neutral'),
              stat('qc_rejected', 'Controlo de qualidade reprovado', r.quality_rejected, r.quality_rejected ? 'danger' : 'neutral', false, `${r.quality_approved} aprovado(s)`),
            ]}
          />
          <SectionCard title="OS em curso agora" icon="clipboard-list" flush>
            {r.open_by_status.length ? (
              <DataTable
                rows={r.open_by_status}
                rowKey={(s) => s.status}
                columns={[
                  { key: 'status', title: 'Estado', flex: 2, minWidth: 200, render: (s) => <Cell>{s.status_label}</Cell> },
                  { key: 'count', title: 'OS', align: 'right', minWidth: 80, render: (s) => <Cell strong>{s.count}</Cell> },
                ]}
              />
            ) : (
              <Text style={styles.pad}>Nenhuma OS em curso.</Text>
            )}
          </SectionCard>
        </View>
      )}
    </QueryState>
  );
}

function FinancialReportView({ period }: { period: Period }) {
  const report = useReport('financial', period);
  return (
    <QueryState query={report} loadingMessage="A calcular…">
      {(r) => (
        <View style={styles.stack}>
          <Stats
            stats={[
              stat('invoiced', 'Facturado (documentos internos)', r.invoiced_total, 'info', true, `${r.invoices_issued} documento(s)`),
              stat('delivered_month_total', 'Recebido (líquido)', r.received_net, 'success', true),
              stat('debts', 'Em dívida (hoje)', r.debts_total, Number(r.debts_total) ? 'warning' : 'neutral', true, `${r.debts_count} documento(s)`),
              stat('overdue', 'Dívida vencida', r.debts_overdue, Number(r.debts_overdue) ? 'danger' : 'neutral', true),
              stat('no_fiscal', 'Sem n.º de factura fiscal', r.invoices_without_fiscal_number, r.invoices_without_fiscal_number ? 'warning' : 'neutral', false, 'Documentos do período por conciliar com o software certificado'),
              stat('cancelled', 'Documentos anulados', r.invoices_cancelled, r.invoices_cancelled ? 'danger' : 'neutral'),
            ]}
          />
          <SectionCard title="Recebimentos por meio de pagamento" icon="cash" flush>
            {r.methods.length ? (
              <DataTable
                rows={r.methods}
                rowKey={(m) => m.method}
                columns={[
                  { key: 'method', title: 'Meio', flex: 2, minWidth: 180, render: (m) => <Cell>{m.method_label}</Cell> },
                  { key: 'received', title: 'Recebido', align: 'right', minWidth: 130, render: (m) => <Cell>{formatKz(m.received)}</Cell> },
                  { key: 'reversed', title: 'Estornado', align: 'right', minWidth: 120, render: (m) => <Cell>{Number(m.reversed) ? formatKz(m.reversed) : '—'}</Cell> },
                  { key: 'net', title: 'Líquido', align: 'right', minWidth: 130, render: (m) => <Cell strong>{formatKz(m.net)}</Cell> },
                ]}
              />
            ) : (
              <Text style={styles.pad}>Sem recebimentos no período.</Text>
            )}
          </SectionCard>
        </View>
      )}
    </QueryState>
  );
}

function ProductivityReportView({ period }: { period: Period }) {
  const report = useReport('productivity', period);
  return (
    <QueryState query={report} loadingMessage="A calcular…">
      {(rows) =>
        rows.length === 0 ? (
          <EmptyState icon="account-wrench-outline" title="Sem dados" description="Não há mecânicos com trabalho registado no período." />
        ) : (
          <SectionCard title="Produtividade por mecânico" icon="account-wrench-outline" tag={rows.length} flush>
            <DataTable
              rows={rows}
              rowKey={(r) => r.mechanic}
              columns={[
                { key: 'name', title: 'Mecânico', flex: 2, minWidth: 180, render: (r) => <Cell strong>{r.name}</Cell> },
                { key: 'tasks', title: 'Tarefas concluídas', align: 'right', minWidth: 130, render: (r) => <Cell>{r.tasks_completed}</Cell> },
                { key: 'hours', title: 'Horas', align: 'right', minWidth: 90, render: (r) => <Cell>{r.hours_worked.toLocaleString('pt-PT')}</Cell> },
                { key: 'orders', title: 'OS entregues', align: 'right', minWidth: 110, render: (r) => <Cell>{r.orders_delivered}</Cell> },
                { key: 'labour', title: 'Mão-de-obra', align: 'right', minWidth: 130, render: (r) => <Cell strong>{formatKz(r.labour)}</Cell> },
                { key: 'qc', title: 'QC reprovado', align: 'right', minWidth: 110, render: (r) => <Cell>{r.quality_rejections || '—'}</Cell> },
              ]}
            />
            <Text style={styles.note}>
              A mão-de-obra (sem IVA) de cada OS entregue reparte-se pelo tempo trabalhado de cada mecânico nas suas tarefas.
            </Text>
          </SectionCard>
        )
      }
    </QueryState>
  );
}

function InventoryReportView({ period }: { period: Period }) {
  const report = useReport('inventory', period);
  return (
    <QueryState query={report} loadingMessage="A calcular…">
      {(r) => (
        <View style={styles.stack}>
          <Stats
            stats={[
              stat('parts_total', 'Valor do stock (custo médio)', r.stock_value, 'info', true, `${r.active_parts} peça(s) activa(s)`),
              stat('low_stock', 'Abaixo do mínimo', r.parts_below_min, r.parts_below_min ? 'warning' : 'neutral'),
              stat('consumed', 'Consumido nas OS (custo)', r.consumed_cost, 'neutral', true),
              stat('purchases', 'Compras recebidas', r.purchases_received, 'success', true),
              stat('losses', 'Perdas em ajustes', r.adjustment_losses, Number(r.adjustment_losses) ? 'danger' : 'neutral', true, Number(r.adjustment_gains) ? `Ganhos: ${formatKz(r.adjustment_gains)}` : undefined),
            ]}
          />
          <SectionCard title="Peças mais consumidas" icon="package-variant-closed" flush>
            {r.top_consumed.length ? (
              <DataTable
                rows={r.top_consumed}
                rowKey={(p) => p.part}
                columns={[
                  { key: 'name', title: 'Peça', flex: 2, minWidth: 200, render: (p) => <Cell strong sub={p.sku}>{p.name}</Cell> },
                  { key: 'qty', title: 'Quantidade', align: 'right', minWidth: 110, render: (p) => <Cell>{formatQty(p.quantity, p.unit)}</Cell> },
                  { key: 'cost', title: 'Custo', align: 'right', minWidth: 130, render: (p) => <Cell strong>{formatKz(p.cost)}</Cell> },
                ]}
              />
            ) : (
              <Text style={styles.pad}>Sem saídas para OS no período.</Text>
            )}
          </SectionCard>
        </View>
      )}
    </QueryState>
  );
}

/** Relatórios: cada perfil vê os da sua área (o Mecânico, só a sua produtividade). */
export function ReportsScreen() {
  const { session } = useAuth();
  const permissions = session?.permissions ?? [];
  const kinds = KINDS.filter((k) => permissions.includes(k.permission));
  const [kind, setKind] = useState<Kind | undefined>(kinds[0]?.value);
  const [preset, setPreset] = useState<Preset>('month');
  const period = useMemo(() => periodFor(preset), [preset]);
  const current = kinds.some((k) => k.value === kind) ? kind : kinds[0]?.value;

  return (
    <Screen>
      <PageHeader title="Relatórios" subtitle={`De ${formatDate(period.from)} a ${formatDate(period.to)}.`} />
      {kinds.length > 1 ? (
        <SegmentedButtons value={current ?? ''} onValueChange={(v) => setKind(v as Kind)} buttons={kinds.map(({ value, label }) => ({ value, label }))} />
      ) : null}
      <SegmentedButtons
        density="small"
        value={preset}
        onValueChange={(v) => setPreset(v as Preset)}
        buttons={[
          { value: 'month', label: 'Este mês' },
          { value: 'last', label: 'Mês anterior' },
          { value: '30d', label: '30 dias' },
          { value: 'year', label: 'Este ano' },
        ]}
      />
      {current === 'orders' ? <OrdersReportView period={period} /> : null}
      {current === 'financial' ? <FinancialReportView period={period} /> : null}
      {current === 'productivity' ? <ProductivityReportView period={period} /> : null}
      {current === 'inventory' ? <InventoryReportView period={period} /> : null}
      {!current ? <EmptyState icon="chart-box-outline" title="Sem relatórios" description="O seu perfil não tem relatórios." /> : null}
    </Screen>
  );
}

const styles = StyleSheet.create({
  stack: { gap: spacing.md },
  stats: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.md },
  pad: { padding: spacing.md, color: colors.textMuted },
  note: { padding: spacing.md, fontSize: 12, color: colors.textMuted },
});
