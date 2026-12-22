import { useRouter } from 'expo-router';
import { useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { Text } from 'react-native-paper';

import { Searchbar } from '@/components/Searchbar';
import { Button } from '@/components/Button';
import { ConfirmDialog } from '@/components/ConfirmDialog';
import { Cell, DataTable } from '@/components/DataTable';
import { EmptyState } from '@/components/EmptyState';
import { PageHeader } from '@/components/PageHeader';
import { Plate } from '@/components/Plate';
import { QueryState } from '@/components/QueryState';
import { Screen } from '@/components/Screen';
import { SectionCard } from '@/components/SectionCard';
import { StatusChip } from '@/components/StatusChip';
import { usePermission } from '@/contexts/AuthContext';
import { useFeedback } from '@/contexts/FeedbackContext';
import { useDebounced } from '@/hooks/useDebounced';
import { colors } from '@/theme/tokens';
import type { ServiceOrder } from '@/types/api';
import { formatDate, formatKz } from '@/utils/format';

import { useOrders, useTransitionOrder } from './queries';

/**
 * Veículos prontos a entregar: OS concluídas (`CONCLUIDA`). "Entregar" faz a transição
 * para `ENTREGUE` — a quilometragem de saída já foi registada ao concluir a OS.
 */
export function DeliveriesScreen() {
  const router = useRouter();
  const canDeliver = usePermission('service_orders.deliver');
  const [search, setSearch] = useState('');
  const term = useDebounced(search.trim());
  const orders = useOrders({ search: term || undefined, status: 'CONCLUIDA' });
  const transition = useTransitionOrder();
  const { notify, notifyError } = useFeedback();
  const [delivering, setDelivering] = useState<ServiceOrder | null>(null);

  const confirm = async () => {
    if (!delivering) return;
    try {
      await transition.mutateAsync({ id: delivering.id, to: 'ENTREGUE' });
      notify(`OS ${delivering.number}: ${delivering.vehicle.plate} entregue ao cliente.`);
      setDelivering(null);
    } catch (error) {
      notifyError(error);
    }
  };

  return (
    <Screen>
      <PageHeader title="Entregar veículo" subtitle="Ordens de serviço concluídas, à espera de entrega. A entrega exige o documento pago (ou crédito autorizado pela Direcção)." />
      <Searchbar placeholder="Número, matrícula ou cliente" value={search} onChangeText={setSearch} />
      <QueryState query={orders} loadingMessage="A carregar veículos prontos…">
        {(page) =>
          page.results.length === 0 ? (
            <EmptyState
              icon="car-side"
              title={term ? 'Nenhum resultado' : 'Nada para entregar'}
              description={term ? 'Tente outro termo.' : 'As OS concluídas aparecem aqui até o veículo ser entregue.'}
            />
          ) : (
            <SectionCard title="Prontos para entrega" icon="car-side" tag={page.count} flush>
              <DataTable
                rows={page.results}
                rowKey={(o) => o.id}
                onRowPress={(o) => router.push(`/orders/${o.id}`)}
                total={page.count}
                columns={[
                  { key: 'number', title: 'Nº OS', minWidth: 150, render: (o) => <Cell id sub={o.completed_at ? `Concluída ${formatDate(o.completed_at)}` : undefined}>{o.number}</Cell> },
                  { key: 'customer', title: 'Cliente', flex: 1.4, minWidth: 180, render: (o) => <Cell strong sub={o.customer.phone || undefined}>{o.customer.name}</Cell> },
                  {
                    key: 'vehicle',
                    title: 'Veículo',
                    flex: 1.2,
                    minWidth: 170,
                    render: (o) => (
                      <View style={styles.vehicle}>
                        <Plate plate={o.vehicle.plate} />
                        <Text style={styles.muted} numberOfLines={1}>
                          {o.vehicle.make} {o.vehicle.model}
                          {o.mileage_out ? ` · ${o.mileage_out.toLocaleString('pt-PT')} km` : ''}
                        </Text>
                      </View>
                    ),
                  },
                  { key: 'total', title: 'Valor', align: 'right', minWidth: 130, render: (o) => <Cell strong>{Number(o.total) ? formatKz(o.total) : '—'}</Cell> },
                  {
                    key: 'payment',
                    title: 'Pagamento',
                    minWidth: 150,
                    render: (o) => {
                      if (Number(o.total) <= 0) return <StatusChip label="Sem valor" tone="delivered" />;
                      if (!o.billing) return <StatusChip label="Sem documento" tone="danger" />;
                      if (o.billing.status === 'PAGA') return <StatusChip label="Pago" tone="success" />;
                      return (
                        <View style={styles.vehicle}>
                          <StatusChip label={o.billing.credit_authorized ? 'Crédito autorizado' : 'Por pagar'} tone={o.billing.credit_authorized ? 'info' : 'warning'} />
                          <Text style={styles.muted}>{formatKz(o.billing.balance)} em dívida</Text>
                        </View>
                      );
                    },
                  },
                  {
                    key: 'deliver',
                    title: '',
                    align: 'right',
                    minWidth: 130,
                    interactive: true,
                    render: (o) =>
                      canDeliver ? (
                        <Button mode="contained" compact icon="car-key" onPress={() => setDelivering(o)}>
                          Entregar
                        </Button>
                      ) : null,
                  },
                ]}
              />
            </SectionCard>
          )
        }
      </QueryState>
      <ConfirmDialog
        visible={delivering !== null}
        title="Entregar veículo"
        message={
          delivering
            ? `Confirma a entrega de ${delivering.vehicle.plate} (OS ${delivering.number}) a ${delivering.customer.name}? A OS passa a "Entregue".`
            : ''
        }
        confirmLabel="Entregar"
        loading={transition.isPending}
        onConfirm={() => void confirm()}
        onDismiss={() => setDelivering(null)}
      />
    </Screen>
  );
}

const styles = StyleSheet.create({
  vehicle: { gap: 3 },
  muted: { color: colors.textMuted, fontSize: 11 },
});
