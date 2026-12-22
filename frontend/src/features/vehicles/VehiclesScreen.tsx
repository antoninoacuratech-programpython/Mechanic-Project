import { useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { Card, Searchbar, Text } from 'react-native-paper';

import { Button } from '@/components/Button';

import { type ActiveFilter, ActiveFilterButtons, activeParam } from '@/components/ActiveFilterButtons';
import { ConfirmDialog } from '@/components/ConfirmDialog';
import { EmptyState } from '@/components/EmptyState';
import { IconButton } from '@/components/IconButton';
import { PageHeader } from '@/components/PageHeader';
import { QueryState } from '@/components/QueryState';
import { Screen } from '@/components/Screen';
import { StatusChip } from '@/components/StatusChip';
import { useDebounced } from '@/hooks/useDebounced';
import { usePermission } from '@/contexts/AuthContext';
import { useFeedback } from '@/contexts/FeedbackContext';
import type { VehicleListParams } from '@/services/api/vehicles';
import { colors, spacing } from '@/theme/tokens';
import type { Vehicle } from '@/types/api';

import { useSetVehicleActive, useVehicles } from './queries';
import { MileageDialog, TransferDialog, VehicleFormDialog } from './VehicleDialogs';

/** Lista de veículos com as acções permitidas ao perfil. Reutilizada no detalhe do cliente. */
export function VehicleList({ params, showOwner = true }: { params: VehicleListParams; showOwner?: boolean }) {
  const vehicles = useVehicles(params);
  const canManage = usePermission('vehicles.manage');
  const canTransfer = usePermission('vehicles.transfer');
  const canMileage = usePermission('vehicles.mileage');
  const canDeactivate = usePermission('vehicles.deactivate');
  const setActive = useSetVehicleActive();
  const { notify, notifyError } = useFeedback();
  const [editing, setEditing] = useState<Vehicle | null>(null);
  const [transferring, setTransferring] = useState<Vehicle | null>(null);
  const [mileage, setMileage] = useState<Vehicle | null>(null);
  const [toggling, setToggling] = useState<Vehicle | null>(null);

  const confirmToggle = async () => {
    if (!toggling) return;
    try {
      await setActive.mutateAsync({ id: toggling.id, active: !toggling.is_active });
      notify(toggling.is_active ? 'Veículo desactivado.' : 'Veículo reactivado.');
    } catch (error) {
      notifyError(error);
    } finally {
      setToggling(null);
    }
  };

  return (
    <>
      <QueryState query={vehicles} loadingMessage="A carregar veículos…">
        {(page) =>
          page.results.length === 0 ? (
            <EmptyState icon="car-off" title="Sem veículos" description="Nenhum veículo corresponde à pesquisa." />
          ) : (
            <View style={styles.list}>
              {page.results.map((v) => (
                <Card key={v.id} mode="outlined" style={!v.is_active && styles.inactive}>
                  <Card.Content style={styles.row}>
                    <View style={styles.texts}>
                      <Text variant="titleMedium">
                        {v.plate} · {[v.make, v.model].filter(Boolean).join(' ')}
                        {v.year ? ` (${v.year})` : ''}
                      </Text>
                      <Text style={styles.muted}>
                        {showOwner ? `${v.customer.name} · ` : ''}
                        {v.current_mileage.toLocaleString('pt-PT')} km
                        {v.fuel_type_label ? ` · ${v.fuel_type_label}` : ''}
                        {v.color ? ` · ${v.color}` : ''}
                      </Text>
                      {!v.is_active ? <StatusChip label="Inactivo" tone="danger" /> : null}
                    </View>
                    <View style={styles.actions}>
                      {canMileage && v.is_active ? (
                        <IconButton icon="speedometer" accessibilityLabel={`Registar quilometragem de ${v.plate}`} onPress={() => setMileage(v)} />
                      ) : null}
                      {canManage ? (
                        <IconButton icon="pencil-outline" accessibilityLabel={`Editar ${v.plate}`} onPress={() => setEditing(v)} />
                      ) : null}
                      {canTransfer && v.is_active ? (
                        <IconButton icon="swap-horizontal" accessibilityLabel={`Transferir ${v.plate}`} onPress={() => setTransferring(v)} />
                      ) : null}
                      {canDeactivate ? (
                        <IconButton
                          icon={v.is_active ? 'archive-outline' : 'archive-arrow-up-outline'}
                          accessibilityLabel={v.is_active ? `Desactivar ${v.plate}` : `Reactivar ${v.plate}`}
                          onPress={() => setToggling(v)}
                        />
                      ) : null}
                    </View>
                  </Card.Content>
                </Card>
              ))}
              {page.count > page.results.length ? (
                <Text style={styles.muted}>
                  A mostrar {page.results.length} de {page.count}. Refine a pesquisa para ver outros.
                </Text>
              ) : null}
            </View>
          )
        }
      </QueryState>
      <VehicleFormDialog visible={editing !== null} vehicle={editing} onDismiss={() => setEditing(null)} />
      <TransferDialog vehicle={transferring} onDismiss={() => setTransferring(null)} />
      <MileageDialog vehicle={mileage} onDismiss={() => setMileage(null)} />
      <ConfirmDialog
        visible={toggling !== null}
        title={toggling?.is_active ? 'Desactivar veículo' : 'Reactivar veículo'}
        message={
          toggling?.is_active
            ? `${toggling.plate} deixa de aparecer nas pesquisas. O histórico é mantido.`
            : `${toggling?.plate ?? ''} volta a estar disponível.`
        }
        confirmLabel={toggling?.is_active ? 'Desactivar' : 'Reactivar'}
        destructive={toggling?.is_active}
        loading={setActive.isPending}
        onConfirm={() => void confirmToggle()}
        onDismiss={() => setToggling(null)}
      />
    </>
  );
}

export function VehiclesScreen() {
  const canManage = usePermission('vehicles.manage');
  const [search, setSearch] = useState('');
  const [filter, setFilter] = useState<ActiveFilter>('active');
  const [creating, setCreating] = useState(false);
  const term = useDebounced(search.trim());

  return (
    <Screen>
      <PageHeader
        title="Veículos"
        subtitle="Viaturas dos clientes, proprietários e quilometragem."
        actions={
          canManage ? (
            <Button mode="contained" icon="car-outline" onPress={() => setCreating(true)}>
              Novo veículo
            </Button>
          ) : null
        }
      />
      <Searchbar placeholder="Matrícula, marca, modelo, VIN ou cliente" value={search} onChangeText={setSearch} />
      <ActiveFilterButtons value={filter} onChange={setFilter} />
      <VehicleList params={{ search: term || undefined, is_active: activeParam(filter) }} />
      <VehicleFormDialog visible={creating} vehicle={null} onDismiss={() => setCreating(false)} />
    </Screen>
  );
}

const styles = StyleSheet.create({
  list: { gap: spacing.md },
  inactive: { opacity: 0.7 },
  row: { flexDirection: 'row', alignItems: 'center', gap: spacing.md, flexWrap: 'wrap' },
  texts: { flex: 1, gap: spacing.xs, minWidth: 200 },
  muted: { color: colors.textMuted },
  actions: { flexDirection: 'row' },
});
