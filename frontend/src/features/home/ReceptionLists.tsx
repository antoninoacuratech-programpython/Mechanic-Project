import { useRouter } from 'expo-router';
import { StyleSheet, View } from 'react-native';
import { Text } from 'react-native-paper';

import { Cell, DataTable } from '@/components/DataTable';
import { QueryState } from '@/components/QueryState';
import { SectionCard } from '@/components/SectionCard';
import { StatusChip } from '@/components/StatusChip';
import { STATUS_TONE } from '@/features/appointments/AgendaScreen';
import { useAppointments } from '@/features/appointments/queries';
import { ORDER_TONE } from '@/features/serviceOrders/OrdersScreen';
import { useOrders } from '@/features/serviceOrders/queries';
import { colors, spacing } from '@/theme/tokens';
import { formatTime, rangeFor } from '@/utils/calendar';
import { formatDateTime } from '@/utils/format';

const LATEST = 6;

/** Listas do painel da recepção: agenda de hoje e últimos atendimentos. */
export function ReceptionLists() {
  const router = useRouter();
  const today = rangeFor('day', new Date());
  const appointments = useAppointments({
    start_from: today.from.toISOString(),
    start_to: today.to.toISOString(),
    status: 'AGENDADO,CONFIRMADO,EM_ATENDIMENTO,CONCLUIDO',
  });
  const orders = useOrders({ page_size: LATEST });

  return (
    <View style={styles.lists}>
      <SectionCard title="Agenda de hoje" icon="calendar-days" tag={appointments.data?.results.length} flush style={styles.card}>
        <QueryState query={appointments} loadingMessage="A carregar agenda…">
          {(page) =>
            page.results.length === 0 ? (
              <Text style={styles.empty}>Sem agendamentos para hoje.</Text>
            ) : (
              <DataTable
                rows={page.results}
                rowKey={(a) => a.id}
                onRowPress={() => router.navigate('/agenda')}
                columns={[
                  { key: 'time', title: 'Hora', flex: 0.6, minWidth: 65, render: (a) => <Cell strong>{formatTime(new Date(a.start_at))}</Cell> },
                  { key: 'vehicle', title: 'Veículo', minWidth: 115, render: (a) => <Cell id sub={a.service}>{a.vehicle.plate}</Cell> },
                  { key: 'customer', title: 'Cliente', flex: 1.3, minWidth: 130, render: (a) => <Cell sub={a.customer.phone}>{a.customer.name}</Cell> },
                  { key: 'status', title: 'Estado', minWidth: 125, render: (a) => <StatusChip label={a.status_label} tone={STATUS_TONE[a.status]} /> },
                ]}
              />
            )
          }
        </QueryState>
      </SectionCard>
      <SectionCard title="Últimos atendimentos" icon="clipboard-list" flush style={styles.card}>
        <QueryState query={orders} loadingMessage="A carregar atendimentos…">
          {(page) =>
            page.results.length === 0 ? (
              <Text style={styles.empty}>Ainda não há atendimentos.</Text>
            ) : (
              <DataTable
                rows={page.results}
                rowKey={(o) => o.id}
                onRowPress={(o) => router.push(`/orders/${o.id}`)}
                columns={[
                  { key: 'number', title: 'Nº OS', flex: 1.2, minWidth: 135, render: (o) => <Cell id sub={formatDateTime(o.received_at)}>{o.number}</Cell> },
                  { key: 'customer', title: 'Cliente', flex: 1.3, minWidth: 130, render: (o) => <Cell sub={o.vehicle.plate}>{o.customer.name}</Cell> },
                  { key: 'status', title: 'Estado', flex: 1.2, minWidth: 150, render: (o) => <StatusChip label={o.status_label} tone={ORDER_TONE[o.status]} /> },
                ]}
              />
            )
          }
        </QueryState>
      </SectionCard>
    </View>
  );
}

const styles = StyleSheet.create({
  lists: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'flex-start', gap: spacing.xl },
  card: { flexGrow: 1, flexShrink: 1, flexBasis: 420, minWidth: 0 },
  empty: { color: colors.textMuted, padding: spacing.lg },
});
