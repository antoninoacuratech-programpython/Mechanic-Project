import { useState } from 'react';
import { ScrollView, StyleSheet, View } from 'react-native';
import { Portal, Text } from 'react-native-paper';

import { Searchbar } from '@/components/Searchbar';
import { Chip, Dialog, TextInput } from '@/components/paper';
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
import { getErrorMessage } from '@/services/api/errors';
import { colors, spacing } from '@/theme/tokens';
import type { Mechanic } from '@/types/api';
import { formatKz } from '@/utils/format';

import { AvailabilityDialog } from './AvailabilityDialog';
import { MechanicFormDialog } from './MechanicFormDialog';
import { useMechanics, useSaveSpecialty, useSetMechanicActive, useSpecialties } from './queries';

function SpecialtiesDialog({ visible, onDismiss }: { visible: boolean; onDismiss: () => void }) {
  const specialties = useSpecialties();
  const save = useSaveSpecialty();
  const { notifyError } = useFeedback();
  const [name, setName] = useState('');
  const [error, setError] = useState<string | null>(null);

  const create = async () => {
    setError(null);
    try {
      await save.mutateAsync({ name: name.trim() });
      setName('');
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  return (
    <Portal>
      <Dialog visible={visible} onDismiss={onDismiss} style={styles.smallDialog}>
        <Dialog.Title>Especialidades</Dialog.Title>
        <Dialog.ScrollArea style={styles.scrollArea}>
          <ScrollView contentContainerStyle={styles.dialogContent}>
            <Text style={styles.muted}>Toque numa especialidade para a desactivar ou reactivar.</Text>
            <QueryState query={specialties} loadingMessage="A carregar…">
              {(page) => (
                <View style={styles.chips}>
                  {page.results.map((s) => (
                    <Chip
                      key={s.id}
                      icon={s.is_active ? 'check' : 'close'}
                      style={!s.is_active && styles.inactive}
                      onPress={() => save.mutateAsync({ id: s.id, is_active: !s.is_active }).catch(notifyError)}
                    >
                      {s.name}
                    </Chip>
                  ))}
                </View>
              )}
            </QueryState>
            <View style={styles.row}>
              <TextInput dense mode="outlined" placeholder="Nova especialidade" value={name} onChangeText={setName} style={styles.grow} />
              <Button mode="outlined" icon="plus" disabled={!name.trim() || save.isPending} onPress={() => void create()}>
                Adicionar
              </Button>
            </View>
            {error ? <Text style={styles.error}>{error}</Text> : null}
          </ScrollView>
        </Dialog.ScrollArea>
        <Dialog.Actions>
          <Button onPress={onDismiss}>Fechar</Button>
        </Dialog.Actions>
      </Dialog>
    </Portal>
  );
}

export function MechanicsScreen() {
  const canManage = usePermission('mechanics.manage');
  const canDeactivate = usePermission('mechanics.deactivate');
  const canManageSpecialties = usePermission('specialties.manage');
  const canSeeCost = usePermission('mechanics.cost');
  const [search, setSearch] = useState('');
  const [filter, setFilter] = useState<ActiveFilter>('active');
  const [specialty, setSpecialty] = useState<string | null>(null);
  const term = useDebounced(search.trim());
  const specialties = useSpecialties();
  const mechanics = useMechanics({
    search: term || undefined,
    is_active: activeParam(filter),
    specialty: specialty ?? undefined,
  });
  const setActive = useSetMechanicActive();
  const { notify, notifyError } = useFeedback();
  const [creating, setCreating] = useState(false);
  const [editing, setEditing] = useState<Mechanic | null>(null);
  const [availability, setAvailability] = useState<Mechanic | null>(null);
  const [toggling, setToggling] = useState<Mechanic | null>(null);
  const [managingSpecialties, setManagingSpecialties] = useState(false);

  const confirmToggle = async () => {
    if (!toggling) return;
    try {
      await setActive.mutateAsync({ id: toggling.id, active: !toggling.is_active });
      notify(toggling.is_active ? 'Mecânico desactivado.' : 'Mecânico reactivado.');
    } catch (error) {
      notifyError(error);
    } finally {
      setToggling(null);
    }
  };

  return (
    <Screen>
      <PageHeader
        title="Mecânicos"
        subtitle="Especialidades, horário e ausências da equipa técnica."
        actions={
          <View style={styles.headerActions}>
            {canManageSpecialties ? (
              <Button icon="tag-multiple-outline" onPress={() => setManagingSpecialties(true)}>
                Especialidades
              </Button>
            ) : null}
            {canManage ? (
              <Button mode="contained" icon="account-wrench-outline" onPress={() => setCreating(true)}>
                Novo mecânico
              </Button>
            ) : null}
          </View>
        }
      />
      <FilterBar>
        <Searchbar placeholder="Nome, telefone ou n.º de funcionário" value={search} onChangeText={setSearch} />
        <ActiveFilterButtons value={filter} onChange={setFilter} />
      </FilterBar>
      <View style={styles.chips}>
        {(specialties.data?.results ?? [])
          .filter((s) => s.is_active)
          .map((s) => (
            <Chip
              key={s.id}
              compact
              selected={specialty === s.id}
              showSelectedOverlay
              onPress={() => setSpecialty(specialty === s.id ? null : s.id)}
            >
              {s.name}
            </Chip>
          ))}
      </View>
      <QueryState query={mechanics} loadingMessage="A carregar mecânicos…">
        {(page) =>
          page.results.length === 0 ? (
            <EmptyState
              icon="account-wrench-outline"
              title={term || specialty ? 'Nenhum resultado' : 'Sem mecânicos'}
              description={
                term || specialty
                  ? 'Altere a pesquisa ou o filtro de especialidade.'
                  : 'Registe a equipa técnica das suas oficinas.'
              }
            />
          ) : (
            <SectionCard title="Mecânicos" icon="user-gear" tag={page.count} flush>
              <DataTable
                rows={page.results}
                rowKey={(m) => m.id}
                total={page.count}
                columns={[
                  { key: 'name', title: 'Nome', flex: 1.4, minWidth: 180, render: (m) => <Cell strong sub={m.employee_code || undefined}>{m.full_name}</Cell> },
                  {
                    key: 'contact',
                    title: 'Contacto',
                    flex: 1.4,
                    minWidth: 200,
                    render: (m) => <Cell sub={m.user ? m.user.email : 'Sem acesso à app'}>{m.phone || 'Sem telefone'}</Cell>,
                  },
                  {
                    key: 'skills',
                    title: 'Especialidades',
                    flex: 1.6,
                    minWidth: 200,
                    render: (m) =>
                      m.skills.length ? (
                        <View style={styles.skills}>
                          {m.skills.map((s) => (
                            <StatusChip key={s.specialty.id} label={`${s.specialty.name} · ${s.level_label}`} tone="info" />
                          ))}
                        </View>
                      ) : (
                        <Cell>—</Cell>
                      ),
                  },
                  ...(canSeeCost
                    ? [{ key: 'cost', title: 'Custo/hora', align: 'right' as const, minWidth: 110, render: (m: Mechanic) => <Cell>{m.hourly_cost ? formatKz(m.hourly_cost) : '—'}</Cell> }]
                    : []),
                  {
                    key: 'status',
                    title: 'Estado',
                    minWidth: 110,
                    render: (m) => <StatusChip label={m.is_active ? 'Activo' : 'Inactivo'} tone={m.is_active ? 'success' : 'danger'} />,
                  },
                  {
                    key: 'actions',
                    title: '',
                    align: 'right',
                    minWidth: 150,
                    render: (m) => (
                      <View style={styles.actions}>
                        <IconButton size={18} iconColor={colors.navy} icon="calendar-clock" accessibilityLabel={`Disponibilidade de ${m.full_name}`} onPress={() => setAvailability(m)} />
                        {canManage ? (
                          <IconButton size={18} iconColor={colors.navy} icon="pencil-outline" accessibilityLabel={`Editar ${m.full_name}`} onPress={() => setEditing(m)} />
                        ) : null}
                        {canDeactivate ? (
                          <IconButton
                            size={18} iconColor={colors.navy} icon={m.is_active ? 'archive-outline' : 'archive-arrow-up-outline'}
                            accessibilityLabel={m.is_active ? `Desactivar ${m.full_name}` : `Reactivar ${m.full_name}`}
                            onPress={() => setToggling(m)}
                          />
                        ) : null}
                      </View>
                    ),
                  },
                ]}
              />
            </SectionCard>
          )
        }
      </QueryState>
      <MechanicFormDialog
        visible={creating || editing !== null}
        mechanic={editing}
        onDismiss={() => {
          setCreating(false);
          setEditing(null);
        }}
      />
      <AvailabilityDialog mechanic={availability} onDismiss={() => setAvailability(null)} />
      <SpecialtiesDialog visible={managingSpecialties} onDismiss={() => setManagingSpecialties(false)} />
      <ConfirmDialog
        visible={toggling !== null}
        title={toggling?.is_active ? 'Desactivar mecânico' : 'Reactivar mecânico'}
        message={
          toggling?.is_active
            ? `${toggling.full_name} deixa de poder receber trabalhos. O histórico é mantido.`
            : `${toggling?.full_name ?? ''} volta a poder receber trabalhos.`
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
  headerActions: { flexDirection: 'row', gap: spacing.sm, flexWrap: 'wrap' },
  muted: { color: colors.textMuted },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  inactive: { opacity: 0.6 },
  skills: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.xs },
  actions: { flexDirection: 'row' },
  smallDialog: { maxWidth: 560, width: '94%', alignSelf: 'center', maxHeight: '90%' },
  scrollArea: { paddingHorizontal: 0 },
  dialogContent: { gap: spacing.md, padding: spacing.lg },
  row: { flexDirection: 'row', gap: spacing.sm, alignItems: 'center' },
  grow: { flex: 1 },
  error: { color: colors.error },
});
