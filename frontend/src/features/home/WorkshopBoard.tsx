import { useRouter } from 'expo-router';
import { StyleSheet, View } from 'react-native';
import { Text } from 'react-native-paper';

import { Button } from '@/components/Button';
import { Cell, DataTable } from '@/components/DataTable';
import { QueryState } from '@/components/QueryState';
import { SectionCard } from '@/components/SectionCard';
import { StatusChip } from '@/components/StatusChip';
import { usePermission } from '@/contexts/AuthContext';
import { ORDER_TONE, PRIORITY_TONE } from '@/features/serviceOrders/OrdersScreen';
import { useOrders, usePartRequests } from '@/features/serviceOrders/queries';
import { colors, layout, spacing } from '@/theme/tokens';
import { formatDate, formatQty } from '@/utils/format';
import { STEP_BY_STATUS } from '@/utils/nextStep';
import { isLate, sortWorkQueue } from '@/utils/workQueue';

const SHOWN = 8;

function WorkQueue() {
  const router = useRouter();
  const orders = useOrders({ status: Object.keys(STEP_BY_STATUS).join(','), page_size: 100 });
  const now = new Date();
  return (
    <SectionCard
      title="Trabalho em curso"
      icon="clipboard-list"
      tag={orders.data?.count}
      flush
      right={
        <Button compact onPress={() => router.navigate('/orders')}>
          Ver todos
        </Button>
      }
    >
      <QueryState query={orders} loadingMessage="A carregar serviços…">
        {(page) =>
          page.results.length === 0 ? (
            <Text style={styles.empty}>Não há serviços em curso.</Text>
          ) : (
            <DataTable
              rows={sortWorkQueue(page.results, now).slice(0, SHOWN)}
              rowKey={(o) => o.id}
              onRowPress={(o) => router.push(`/orders/${o.id}`)}
              columns={[
                {
                  key: 'vehicle',
                  title: 'Veículo',
                  flex: 1.4,
                  minWidth: 165,
                  render: (o) => (
                    <Cell strong sub={`${o.vehicle.make} ${o.vehicle.model} · ${o.customer.name}`}>
                      {o.vehicle.plate}
                    </Cell>
                  ),
                },
                {
                  key: 'status',
                  title: 'Estado',
                  minWidth: 150,
                  render: (o) => (
                    <View style={styles.chips}>
                      <StatusChip label={o.status_label} tone={ORDER_TONE[o.status]} />
                      {o.priority === 'ALTA' || o.priority === 'URGENTE' ? <StatusChip label={o.priority_label} tone={PRIORITY_TONE[o.priority]} /> : null}
                    </View>
                  ),
                },
                {
                  key: 'next',
                  title: 'A seguir',
                  flex: 1.4,
                  minWidth: 175,
                  render: (o) => <Cell sub={o.responsible ? o.responsible.full_name : 'Sem responsável'}>{STEP_BY_STATUS[o.status]}</Cell>,
                },
                {
                  key: 'date',
                  title: 'Prazo',
                  minWidth: 125,
                  render: (o) =>
                    isLate(o, now) ? (
                      <Cell sub={<Text style={styles.late}>Atrasado</Text>}>{formatDate(o.promised_at)}</Cell>
                    ) : (
                      <Cell sub={`Entrada ${formatDate(o.received_at)}`}>{o.promised_at ? formatDate(o.promised_at) : 'Sem prazo'}</Cell>
                    ),
                },
              ]}
            />
          )
        }
      </QueryState>
    </SectionCard>
  );
}

/** Pedidos dos mecânicos à espera da validação do chefe. */
function PartsToValidate() {
  const router = useRouter();
  const requests = usePartRequests({ status: 'PENDENTE' });
  return (
    <SectionCard
      title="Peças por validar"
      icon="dolly"
      tag={requests.data?.count}
      flush
      right={
        <Button compact onPress={() => router.navigate('/part-requests')}>
          Abrir pedidos
        </Button>
      }
    >
      <QueryState query={requests} loadingMessage="A carregar pedidos…">
        {(page) =>
          page.results.length === 0 ? (
            <Text style={styles.empty}>Nenhum pedido à espera de validação.</Text>
          ) : (
            <DataTable
              rows={page.results.slice(0, SHOWN)}
              rowKey={(r) => r.id}
              onRowPress={() => router.navigate('/part-requests')}
              columns={[
                { key: 'part', title: 'Peça', flex: 1.6, minWidth: 180, render: (r) => <Cell strong sub={`${r.vehicle_plate} · ${r.order_number}`}>{r.description}</Cell> },
                { key: 'by', title: 'Pedido por', minWidth: 130, render: (r) => <Cell sub={formatDate(r.created_at)}>{r.requested_by ?? '—'}</Cell> },
                { key: 'quantity', title: 'Qtd.', align: 'right', flex: 0.5, minWidth: 70, render: (r) => <Cell>{formatQty(r.quantity, r.part_unit)}</Cell> },
                {
                  key: 'stock',
                  title: 'Stock',
                  align: 'right',
                  flex: 0.5,
                  minWidth: 70,
                  render: (r) => <Cell>{r.stock_quantity === null ? '—' : formatQty(r.stock_quantity, r.part_unit)}</Cell>,
                },
              ]}
            />
          )
        }
      </QueryState>
    </SectionCard>
  );
}

/** Listas do painel da oficina: a fila de trabalho e, para quem valida, os pedidos de peças. */
export function WorkshopBoard() {
  const canValidate = usePermission('part_requests.validate');
  return (
    <View style={styles.board}>
      <WorkQueue />
      {canValidate ? <PartsToValidate /> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  board: { gap: layout.cardGap },
  chips: { gap: spacing.xs },
  empty: { color: colors.textMuted, paddingHorizontal: 20, paddingVertical: spacing.xl },
  late: { fontSize: 12, lineHeight: 17, color: colors.error },
});
