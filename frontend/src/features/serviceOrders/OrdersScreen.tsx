import { useRouter } from 'expo-router';
import { useEffect, useState } from 'react';
import { ScrollView, StyleSheet, View } from 'react-native';
import { Chip, Dialog, Portal, Searchbar, SegmentedButtons, Text, TextInput } from 'react-native-paper';

import { Button } from '@/components/Button';

import { Cell, DataTable } from '@/components/DataTable';
import { EmptyState } from '@/components/EmptyState';
import { PageHeader } from '@/components/PageHeader';
import { QueryState } from '@/components/QueryState';
import { Plate } from '@/components/Plate';
import { Screen } from '@/components/Screen';
import { SectionCard } from '@/components/SectionCard';
import { StatusChip } from '@/components/StatusChip';
import { usePermission } from '@/contexts/AuthContext';
import { CustomerPicker } from '@/features/customers/CustomerPicker';
import { useVehicles } from '@/features/vehicles/queries';
import { useWorkshops } from '@/features/workshops/queries';
import { useDebounced } from '@/hooks/useDebounced';
import { ApiError, getErrorMessage } from '@/services/api/errors';
import { colors, spacing, statusColors, type StatusTone } from '@/theme/tokens';
import type { CustomerRef, OrderStatus, Priority } from '@/types/api';
import { formatDate, formatKz } from '@/utils/format';

import { useCreateOrder, useOrders } from './queries';

export const ORDER_TONE: Record<OrderStatus, StatusTone> = {
  // Badges fixos do guia (§4.6).
  ABERTA: 'info',
  EM_DIAGNOSTICO: 'diagnostic',
  AGUARDANDO_APROVACAO: 'warning',
  APROVADA: 'info',
  EM_EXECUCAO: 'progress',
  AGUARDANDO_PECAS: 'warning',
  CONTROLO_QUALIDADE: 'progress',
  CONCLUIDA: 'success',
  ENTREGUE: 'delivered',
  CANCELADA: 'danger',
};

export const PRIORITY_TONE: Record<Priority, StatusTone> = {
  BAIXA: 'info',
  NORMAL: 'info',
  ALTA: 'warning',
  URGENTE: 'danger',
};

const FILTERS = {
  active: 'ABERTA,EM_DIAGNOSTICO,AGUARDANDO_APROVACAO,APROVADA,EM_EXECUCAO,AGUARDANDO_PECAS,CONTROLO_QUALIDADE',
  pending: 'AGUARDANDO_APROVACAO,AGUARDANDO_PECAS',
  done: 'CONCLUIDA,ENTREGUE',
  all: undefined,
} as const;
type Filter = keyof typeof FILTERS;

export function NewOrderDialog({ visible, onDismiss }: { visible: boolean; onDismiss: () => void }) {
  const router = useRouter();
  const create = useCreateOrder();
  const workshops = useWorkshops('');
  const [workshopId, setWorkshopId] = useState<string | null>(null);
  const [customer, setCustomer] = useState<CustomerRef | null>(null);
  const [vehicleId, setVehicleId] = useState<string | null>(null);
  const [mileage, setMileage] = useState('');
  const [priority, setPriority] = useState<Priority>('NORMAL');
  const [notes, setNotes] = useState('');
  const [reason, setReason] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const vehicles = useVehicles({ customer: customer?.id, is_active: true }, Boolean(customer));
  const active = (workshops.data?.results ?? []).filter((w) => w.is_active);
  const vehicle = vehicles.data?.results.find((v) => v.id === vehicleId);

  useEffect(() => {
    if (!visible) return;
    setCustomer(null);
    setVehicleId(null);
    setMileage('');
    setPriority('NORMAL');
    setNotes('');
    setReason(null);
    setError(null);
    setWorkshopId(null);
  }, [visible]);
  useEffect(() => {
    if (visible && !workshopId && active.length === 1) setWorkshopId(active[0].id);
  }, [visible, workshopId, active]);

  const ready = workshopId && customer && vehicleId && /^\d+$/.test(mileage.trim());

  const submit = async () => {
    if (!ready) return;
    setError(null);
    try {
      const order = await create.mutateAsync({
        workshop: workshopId!,
        customer: customer!.id,
        vehicle: vehicleId!,
        mileage_in: Number(mileage),
        mileage_override_reason: reason ?? undefined,
        priority,
        customer_notes: notes,
      });
      onDismiss();
      router.push(`/orders/${order.id}`);
    } catch (err) {
      if (err instanceof ApiError && err.code === 'MILEAGE_DECREASE_REQUIRES_REASON') {
        setReason('');
        return;
      }
      setError(getErrorMessage(err));
    }
  };

  return (
    <Portal>
      <Dialog visible={visible} onDismiss={onDismiss} style={styles.dialog}>
        <Dialog.Title>Abrir ordem de serviço</Dialog.Title>
        <Dialog.ScrollArea style={styles.scrollArea}>
          <ScrollView contentContainerStyle={styles.dialogContent} keyboardShouldPersistTaps="handled">
            {active.length > 1 ? (
              <View style={styles.chips}>
                {active.map((w) => (
                  <Chip key={w.id} icon="garage" selected={workshopId === w.id} showSelectedOverlay onPress={() => setWorkshopId(w.id)}>
                    {w.name}
                  </Chip>
                ))}
              </View>
            ) : null}
            <CustomerPicker label="Cliente" value={customer} onChange={(c) => { setCustomer(c); setVehicleId(null); }} />
            {customer ? (
              <View style={styles.chips}>
                {(vehicles.data?.results ?? []).map((v) => (
                  <Chip key={v.id} icon="car" selected={vehicleId === v.id} showSelectedOverlay onPress={() => setVehicleId(v.id)}>
                    {v.plate} · {v.make} {v.model}
                  </Chip>
                ))}
              </View>
            ) : null}
            <TextInput
              mode="outlined"
              label="Quilometragem de entrada (km)"
              keyboardType="number-pad"
              value={mileage}
              onChangeText={(v) => { setMileage(v); setReason(null); }}
              placeholder={vehicle ? `Última: ${vehicle.current_mileage.toLocaleString('pt-PT')} km` : undefined}
            />
            {reason !== null ? (
              <View style={styles.warning}>
                <Text style={styles.warningText}>A leitura é inferior à última registada. Indique o motivo.</Text>
                <TextInput dense mode="outlined" label="Motivo" value={reason} onChangeText={setReason} />
              </View>
            ) : null}
            <Text variant="labelLarge">Prioridade</Text>
            <SegmentedButtons
              value={priority}
              onValueChange={(v) => setPriority(v as Priority)}
              buttons={[
                { value: 'BAIXA', label: 'Baixa' },
                { value: 'NORMAL', label: 'Normal' },
                { value: 'ALTA', label: 'Alta' },
                { value: 'URGENTE', label: 'Urgente' },
              ]}
            />
            <TextInput mode="outlined" label="Pedido do cliente / observações" value={notes} onChangeText={setNotes} multiline />
            <Text style={styles.note}>Se o veículo já tem diagnóstico, abra a OS a partir do diagnóstico para aproveitar os dados.</Text>
            {error ? <Text style={styles.error}>{error}</Text> : null}
          </ScrollView>
        </Dialog.ScrollArea>
        <Dialog.Actions>
          <Button onPress={onDismiss}>Cancelar</Button>
          <Button mode="contained" disabled={!ready || create.isPending || (reason !== null && !reason.trim())} loading={create.isPending} onPress={() => void submit()}>
            Abrir OS
          </Button>
        </Dialog.Actions>
      </Dialog>
    </Portal>
  );
}

export function OrdersScreen() {
  const router = useRouter();
  const canManage = usePermission('service_orders.manage');
  const [search, setSearch] = useState('');
  const [filter, setFilter] = useState<Filter>('active');
  const [creating, setCreating] = useState(false);
  const term = useDebounced(search.trim());
  const orders = useOrders({ search: term || undefined, status: FILTERS[filter] });

  return (
    <Screen>
      <PageHeader
        title="Ordens de serviço"
        subtitle="Trabalho em curso na oficina, do pedido à entrega."
        actions={
          canManage ? (
            <Button mode="contained" icon="clipboard-plus-outline" onPress={() => setCreating(true)}>
              Nova OS
            </Button>
          ) : null
        }
      />
      <Searchbar placeholder="Número, matrícula ou cliente" value={search} onChangeText={setSearch} />
      <SegmentedButtons
        value={filter}
        onValueChange={(v) => setFilter(v as Filter)}
        buttons={[
          { value: 'active', label: 'Em curso' },
          { value: 'pending', label: 'Pendentes' },
          { value: 'done', label: 'Concluídas' },
          { value: 'all', label: 'Todas' },
        ]}
      />
      <QueryState query={orders} loadingMessage="A carregar ordens de serviço…">
        {(page) =>
          page.results.length === 0 ? (
            <EmptyState icon="clipboard-text-outline" title="Sem ordens de serviço" description="Abra uma OS quando o veículo der entrada na oficina." />
          ) : (
            <SectionCard title="Ordens de serviço" icon="clipboard-list" tag={page.count} flush>
              <DataTable
                rows={page.results}
                rowKey={(o) => o.id}
                onRowPress={(o) => router.push(`/orders/${o.id}`)}
                total={page.count}
                columns={[
                  { key: 'number', title: 'Nº OS', minWidth: 150, render: (o) => <Cell id sub={`Entrada ${formatDate(o.received_at)}`}>{o.number}</Cell> },
                  { key: 'customer', title: 'Cliente', flex: 1.4, minWidth: 180, render: (o) => <Cell strong sub={o.responsible?.full_name}>{o.customer.name}</Cell> },
                  {
                    key: 'vehicle',
                    title: 'Veículo',
                    flex: 1.4,
                    minWidth: 180,
                    render: (o) => (
                      <View style={styles.vehicle}>
                        <Plate plate={o.vehicle.plate} />
                        <Text style={styles.muted} numberOfLines={1}>{o.vehicle.make} {o.vehicle.model}</Text>
                      </View>
                    ),
                  },
                  {
                    key: 'status',
                    title: 'Estado',
                    minWidth: 170,
                    render: (o) => (
                      <View style={styles.chips}>
                        <StatusChip label={o.status_label} tone={ORDER_TONE[o.status]} />
                        {o.priority !== 'NORMAL' ? <StatusChip label={o.priority_label} tone={PRIORITY_TONE[o.priority]} /> : null}
                      </View>
                    ),
                  },
                  { key: 'promised', title: 'Previsão', minWidth: 110, render: (o) => <Cell>{o.promised_at ? formatDate(o.promised_at) : '—'}</Cell> },
                  { key: 'total', title: 'Valor', align: 'right', minWidth: 130, render: (o) => <Cell strong>{Number(o.total) ? formatKz(o.total) : '—'}</Cell> },
                ]}
              />
            </SectionCard>
          )
        }
      </QueryState>
      <NewOrderDialog visible={creating} onDismiss={() => setCreating(false)} />
    </Screen>
  );
}

const styles = StyleSheet.create({
  vehicle: { gap: 3 },
  note: { color: colors.textMuted },
  muted: { color: colors.textMuted, fontSize: 11 },
  error: { color: colors.error },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm, alignItems: 'center' },
  dialog: { maxWidth: 560, width: '94%', alignSelf: 'center', maxHeight: '94%' },
  scrollArea: { paddingHorizontal: 0 },
  dialogContent: { gap: spacing.md, padding: spacing.lg },
  warning: { backgroundColor: statusColors.warning.background, padding: spacing.md, borderRadius: 8, gap: spacing.sm },
  warningText: { color: statusColors.warning.text },
});
