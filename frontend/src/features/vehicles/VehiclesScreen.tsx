import { useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { Text } from 'react-native-paper';

import { Searchbar } from '@/components/Searchbar';
import { Button } from '@/components/Button';

import { type ActiveFilter, ActiveFilterButtons, activeParam } from '@/components/ActiveFilterButtons';
import { ConfirmDialog } from '@/components/ConfirmDialog';
import { Cell, DataTable } from '@/components/DataTable';
import { EmptyState } from '@/components/EmptyState';
import { IconButton } from '@/components/IconButton';
import { FilterBar } from '@/components/FilterBar';
import { PageHeader } from '@/components/PageHeader';
import { Plate } from '@/components/Plate';
import { QueryState } from '@/components/QueryState';
import { Screen } from '@/components/Screen';
import { SectionCard } from '@/components/SectionCard';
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
            <SectionCard title="Veículos" icon="car" tag={page.count} flush>
              <DataTable
                rows={page.results}
                rowKey={(v) => v.id}
                total={page.count}
                columns={[
                  { key: 'plate', title: 'Matrícula', minWidth: 130, render: (v) => <Plate plate={v.plate} /> },
                  {
                    key: 'vehicle',
                    title: 'Veículo',
                    flex: 1.5,
                    minWidth: 190,
                    render: (v) => (
                      <Cell strong sub={[v.year, v.fuel_type_label, v.color].filter(Boolean).join(' · ') || undefined}>
                        {[v.make, v.model].filter(Boolean).join(' ')}
                      </Cell>
                    ),
                  },
                  ...(showOwner
                    ? [{ key: 'owner', title: 'Proprietário', flex: 1.4, minWidth: 180, render: (v: Vehicle) => <Cell>{v.customer.name}</Cell> }]
                    : []),
                  { key: 'mileage', title: 'Quilometragem', align: 'right', minWidth: 130, render: (v) => <Cell>{v.current_mileage.toLocaleString('pt-PT')} km</Cell> },
                  {
                    key: 'status',
                    title: 'Estado',
                    minWidth: 110,
                    render: (v) => <StatusChip label={v.is_active ? 'Activo' : 'Inactivo'} tone={v.is_active ? 'success' : 'danger'} />,
                  },
                  {
                    key: 'actions',
                    title: '',
                    align: 'right',
                    minWidth: 190,
                    render: (v) => (
                      <View style={styles.actions}>
                        {canMileage && v.is_active ? (
                          <IconButton size={18} iconColor={colors.navy} icon="speedometer" accessibilityLabel={`Registar quilometragem de ${v.plate}`} onPress={() => setMileage(v)} />
                        ) : null}
                        {canManage ? (
                          <IconButton size={18} iconColor={colors.navy} icon="pencil-outline" accessibilityLabel={`Editar ${v.plate}`} onPress={() => setEditing(v)} />
                        ) : null}
                        {canTransfer && v.is_active ? (
                          <IconButton size={18} iconColor={colors.navy} icon="swap-horizontal" accessibilityLabel={`Transferir ${v.plate}`} onPress={() => setTransferring(v)} />
                        ) : null}
                        {canDeactivate ? (
                          <IconButton
                            size={18} iconColor={colors.navy} icon={v.is_active ? 'archive-outline' : 'archive-arrow-up-outline'}
                            accessibilityLabel={v.is_active ? `Desactivar ${v.plate}` : `Reactivar ${v.plate}`}
                            onPress={() => setToggling(v)}
                          />
                        ) : null}
                      </View>
                    ),
                  },
                ]}
              />
              {page.count > page.results.length ? <Text style={styles.more}>Refine a pesquisa para ver os restantes veículos.</Text> : null}
            </SectionCard>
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
      <FilterBar>
        <Searchbar placeholder="Matrícula, marca, modelo, VIN ou cliente" value={search} onChangeText={setSearch} />
        <ActiveFilterButtons value={filter} onChange={setFilter} />
      </FilterBar>
      <VehicleList params={{ search: term || undefined, is_active: activeParam(filter) }} />
      <VehicleFormDialog visible={creating} vehicle={null} onDismiss={() => setCreating(false)} />
    </Screen>
  );
}

const styles = StyleSheet.create({
  actions: { flexDirection: 'row' },
  more: { color: colors.textMuted, paddingHorizontal: 20, paddingBottom: spacing.md },
});
