import { useState } from 'react';
import { ScrollView, StyleSheet, View } from 'react-native';
import { Portal, Text } from 'react-native-paper';

import { Searchbar } from '@/components/Searchbar';
import { Dialog, TextInput } from '@/components/paper';
import { Button } from '@/components/Button';

import { type ActiveFilter, ActiveFilterButtons, activeParam } from '@/components/ActiveFilterButtons';
import { ConfirmDialog } from '@/components/ConfirmDialog';
import { Cell, DataTable } from '@/components/DataTable';
import { EmptyState } from '@/components/EmptyState';
import { IconButton } from '@/components/IconButton';
import { FilterBar } from '@/components/FilterBar';
import { PageHeader } from '@/components/PageHeader';
import { QueryState } from '@/components/QueryState';
import { Screen } from '@/components/Screen';
import { SectionCard } from '@/components/SectionCard';
import { StatusChip } from '@/components/StatusChip';
import { usePermission } from '@/contexts/AuthContext';
import { useFeedback } from '@/contexts/FeedbackContext';
import { useDebounced } from '@/hooks/useDebounced';
import { VehicleFormDialog } from '@/features/vehicles/VehicleDialogs';
import { VehicleList } from '@/features/vehicles/VehiclesScreen';
import { getErrorMessage } from '@/services/api/errors';
import { colors, spacing } from '@/theme/tokens';
import type { Customer } from '@/types/api';

import { CustomerFormDialog } from './CustomerFormDialog';
import { useAddContact, useCustomer, useCustomers, useRemoveContact, useSetCustomerActive } from './queries';

function ContactsSection({ customerId, canManage }: { customerId: string; canManage: boolean }) {
  const detail = useCustomer(customerId);
  const add = useAddContact();
  const remove = useRemoveContact();
  const { notifyError } = useFeedback();
  const [name, setName] = useState('');
  const [role, setRole] = useState('');
  const [phone, setPhone] = useState('');
  const [error, setError] = useState<string | null>(null);

  const submit = async () => {
    setError(null);
    try {
      await add.mutateAsync({ customer: customerId, name: name.trim(), role: role.trim(), phone: phone.trim() });
      setName('');
      setRole('');
      setPhone('');
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  return (
    <QueryState query={detail} loadingMessage="A carregar contactos…">
      {(customer) => (
        <View style={styles.section}>
          <Text variant="titleSmall">Contactos adicionais</Text>
          {customer.contacts.length === 0 ? <Text style={styles.muted}>Sem contactos adicionais.</Text> : null}
          {customer.contacts.map((c) => (
            <View key={c.id} style={styles.row}>
              <Text style={styles.texts}>
                {c.name}
                {c.role ? ` (${c.role})` : ''}
                {c.phone ? ` · ${c.phone}` : ''}
                {c.email ? ` · ${c.email}` : ''}
              </Text>
              {canManage ? (
                <IconButton
                  icon="delete-outline"
                  accessibilityLabel={`Remover ${c.name}`}
                  onPress={() => remove.mutateAsync(c.id).catch(notifyError)}
                />
              ) : null}
            </View>
          ))}
          {canManage ? (
            <View style={styles.contactForm}>
              <TextInput dense mode="outlined" placeholder="Nome" value={name} onChangeText={setName} style={styles.grow} />
              <TextInput dense mode="outlined" placeholder="Função (ex.: motorista)" value={role} onChangeText={setRole} style={styles.grow} />
              <TextInput dense mode="outlined" placeholder="Telefone" value={phone} onChangeText={setPhone} keyboardType="phone-pad" style={styles.grow} />
              <Button mode="outlined" icon="plus" disabled={!name.trim() || add.isPending} loading={add.isPending} onPress={() => void submit()}>
                Adicionar
              </Button>
            </View>
          ) : null}
          {error ? <Text style={styles.error}>{error}</Text> : null}
        </View>
      )}
    </QueryState>
  );
}

function CustomerDetailDialog({ customer, onDismiss }: { customer: Customer | null; onDismiss: () => void }) {
  const canManage = usePermission('customers.manage');
  const canAddVehicle = usePermission('vehicles.manage');
  const [addingVehicle, setAddingVehicle] = useState(false);
  if (!customer) return null;
  return (
    <Portal>
      <Dialog visible onDismiss={onDismiss} style={styles.dialog}>
        <Dialog.Title>{customer.name}</Dialog.Title>
        <Dialog.ScrollArea style={styles.scrollArea}>
          <ScrollView contentContainerStyle={styles.detail}>
            <Text style={styles.muted}>
              {[customer.customer_type_label, customer.phone, customer.email, customer.nif && `NIF ${customer.nif}`]
                .filter(Boolean)
                .join(' · ')}
            </Text>
            {customer.address ? <Text>{customer.address}</Text> : null}
            {customer.notes ? <Text style={styles.muted}>Obs.: {customer.notes}</Text> : null}
            <ContactsSection customerId={customer.id} canManage={canManage && customer.is_active} />
            <View style={styles.section}>
              <View style={styles.row}>
                <Text variant="titleSmall" style={styles.texts}>
                  Veículos
                </Text>
                {canAddVehicle && customer.is_active ? (
                  <Button icon="plus" onPress={() => setAddingVehicle(true)}>
                    Adicionar veículo
                  </Button>
                ) : null}
              </View>
              <VehicleList params={{ customer: customer.id }} showOwner={false} />
            </View>
          </ScrollView>
        </Dialog.ScrollArea>
        <Dialog.Actions>
          <Button onPress={onDismiss}>Fechar</Button>
        </Dialog.Actions>
      </Dialog>
      <VehicleFormDialog
        visible={addingVehicle}
        vehicle={null}
        presetCustomer={{ id: customer.id, name: customer.name, phone: customer.phone }}
        onDismiss={() => setAddingVehicle(false)}
      />
    </Portal>
  );
}

export function CustomersScreen() {
  const canManage = usePermission('customers.manage');
  const canDeactivate = usePermission('customers.deactivate');
  const [search, setSearch] = useState('');
  const [filter, setFilter] = useState<ActiveFilter>('active');
  const term = useDebounced(search.trim());
  const customers = useCustomers({ search: term || undefined, is_active: activeParam(filter) });
  const setActive = useSetCustomerActive();
  const { notify, notifyError } = useFeedback();
  const [editing, setEditing] = useState<Customer | null>(null);
  const [creating, setCreating] = useState(false);
  const [viewing, setViewing] = useState<Customer | null>(null);
  const [toggling, setToggling] = useState<Customer | null>(null);

  const confirmToggle = async () => {
    if (!toggling) return;
    try {
      await setActive.mutateAsync({ id: toggling.id, active: !toggling.is_active });
      notify(toggling.is_active ? 'Cliente desactivado.' : 'Cliente reactivado.');
    } catch (error) {
      notifyError(error);
    } finally {
      setToggling(null);
    }
  };

  return (
    <Screen>
      <PageHeader
        title="Clientes"
        subtitle="Particulares e empresas, contactos e veículos associados."
        actions={
          canManage ? (
            <Button mode="contained" icon="account-plus-outline" onPress={() => setCreating(true)}>
              Novo cliente
            </Button>
          ) : null
        }
      />
      <FilterBar>
        <Searchbar placeholder="Nome, telefone, NIF, e-mail ou matrícula" value={search} onChangeText={setSearch} />
        <ActiveFilterButtons value={filter} onChange={setFilter} />
      </FilterBar>
      <QueryState query={customers} loadingMessage="A carregar clientes…">
        {(page) =>
          page.results.length === 0 ? (
            <EmptyState
              icon="account-search-outline"
              title={search ? 'Nenhum resultado' : 'Sem clientes'}
              description={search ? 'Tente outro termo de pesquisa.' : 'Registe o primeiro cliente da oficina.'}
            />
          ) : (
            <SectionCard title="Clientes" icon="users" tag={page.count} flush>
              <DataTable
                rows={page.results}
                rowKey={(c) => c.id}
                total={page.count}
                columns={[
                  { key: 'name', title: 'Nome', flex: 1.6, minWidth: 200, render: (c) => <Cell strong sub={c.nif ? `NIF ${c.nif}` : undefined}>{c.name}</Cell> },
                  { key: 'contact', title: 'Contacto', flex: 1.4, minWidth: 180, render: (c) => <Cell sub={c.email || undefined}>{c.phone || (c.email ? '' : 'Sem contactos')}</Cell> },
                  { key: 'type', title: 'Tipo', minWidth: 120, render: (c) => <Cell>{c.customer_type_label}</Cell> },
                  { key: 'vehicles', title: 'Veículos', align: 'right', minWidth: 90, render: (c) => <Cell>{c.vehicle_count}</Cell> },
                  {
                    key: 'status',
                    title: 'Estado',
                    minWidth: 110,
                    render: (c) => <StatusChip label={c.is_active ? 'Activo' : 'Inactivo'} tone={c.is_active ? 'success' : 'danger'} />,
                  },
                  {
                    key: 'actions',
                    title: '',
                    align: 'right',
                    minWidth: 140,
                    render: (c) => (
                      // Linha não clicável: botões dentro de uma linha-botão seriam HTML inválido.
                      <View style={styles.actions}>
                        <IconButton icon="eye" size={18} iconColor={colors.navy} accessibilityLabel={`Ver ${c.name}`} onPress={() => setViewing(c)} />
                        {canManage ? (
                          <IconButton icon="pencil-outline" size={18} iconColor={colors.navy} accessibilityLabel={`Editar ${c.name}`} onPress={() => setEditing(c)} />
                        ) : null}
                        {canDeactivate ? (
                          <IconButton
                            icon={c.is_active ? 'archive-outline' : 'archive-arrow-up-outline'}
                            size={18}
                            iconColor={colors.navy}
                            accessibilityLabel={c.is_active ? `Desactivar ${c.name}` : `Reactivar ${c.name}`}
                            onPress={() => setToggling(c)}
                          />
                        ) : null}
                      </View>
                    ),
                  },
                ]}
              />
              {page.count > page.results.length ? (
                <Text style={styles.more}>Refine a pesquisa para ver os restantes clientes.</Text>
              ) : null}
            </SectionCard>
          )
        }
      </QueryState>
      <CustomerFormDialog
        visible={creating || editing !== null}
        customer={editing}
        onDismiss={() => {
          setCreating(false);
          setEditing(null);
        }}
      />
      <CustomerDetailDialog customer={viewing} onDismiss={() => setViewing(null)} />
      <ConfirmDialog
        visible={toggling !== null}
        title={toggling?.is_active ? 'Desactivar cliente' : 'Reactivar cliente'}
        message={
          toggling?.is_active
            ? `${toggling.name} deixa de poder ser usado em novos registos. O histórico é mantido.`
            : `${toggling?.name ?? ''} volta a estar disponível.`
        }
        confirmLabel={toggling?.is_active ? 'Desactivar' : 'Reactivar'}
        destructive={toggling?.is_active}
        loading={setActive.isPending}
        onConfirm={() => void confirmToggle()}
        onDismiss={() => setToggling(null)}
      />
    </Screen>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', alignItems: 'center', gap: spacing.md, flexWrap: 'wrap' },
  texts: { flex: 1, gap: spacing.xs, minWidth: 180 },
  muted: { color: colors.textMuted },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  actions: { flexDirection: 'row' },
  more: { color: colors.textMuted, fontSize: 12, paddingHorizontal: spacing.lg, paddingBottom: spacing.md },
  dialog: { maxWidth: 760, width: '96%', alignSelf: 'center', maxHeight: '94%' },
  scrollArea: { paddingHorizontal: 0 },
  detail: { gap: spacing.md, padding: spacing.lg },
  section: { gap: spacing.sm },
  contactForm: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm, alignItems: 'center' },
  grow: { flexGrow: 1, flexBasis: 160 },
  error: { color: colors.error },
});
