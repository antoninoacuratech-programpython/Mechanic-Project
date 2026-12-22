import { useState } from 'react';
import { ScrollView, StyleSheet, View } from 'react-native';
import { Card, Chip, Dialog, Portal, Searchbar, Text, TextInput } from 'react-native-paper';

import { Button } from '@/components/Button';

import { type ActiveFilter, ActiveFilterButtons, activeParam } from '@/components/ActiveFilterButtons';
import { ConfirmDialog } from '@/components/ConfirmDialog';
import { EmptyState } from '@/components/EmptyState';
import { IconButton } from '@/components/IconButton';
import { PageHeader } from '@/components/PageHeader';
import { QueryState } from '@/components/QueryState';
import { Screen } from '@/components/Screen';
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
        subtitle="Equipa técnica por oficina, especialidades, horário e ausências."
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
      <Searchbar placeholder="Nome, telefone ou n.º de funcionário" value={search} onChangeText={setSearch} />
      <ActiveFilterButtons value={filter} onChange={setFilter} />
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
            <View style={styles.list}>
              {page.results.map((m) => (
                <Card key={m.id} mode="outlined" style={!m.is_active && styles.inactive}>
                  <Card.Content style={styles.cardRow}>
                    <View style={styles.texts}>
                      <Text variant="titleMedium">
                        {m.full_name}
                        {m.employee_code ? ` · ${m.employee_code}` : ''}
                      </Text>
                      <Text style={styles.muted}>
                        {[m.employee_code, m.phone,m.user ? `conta: ${m.user.email}` : 'sem acesso à app']
                          .filter(Boolean)
                          .join(' · ')}
                        {canSeeCost && m.hourly_cost ? ` · ${formatKz(m.hourly_cost)}/h` : ''}
                      </Text>
                      <View style={styles.chips}>
                        {m.skills.map((s) => (
                          <StatusChip key={s.specialty.id} label={`${s.specialty.name} · ${s.level_label}`} tone="info" />
                        ))}
                        {!m.is_active ? <StatusChip label="Inactivo" tone="danger" /> : null}
                      </View>
                    </View>
                    <View style={styles.actions}>
                      <IconButton icon="calendar-clock" accessibilityLabel={`Disponibilidade de ${m.full_name}`} onPress={() => setAvailability(m)} />
                      {canManage ? (
                        <IconButton icon="pencil-outline" accessibilityLabel={`Editar ${m.full_name}`} onPress={() => setEditing(m)} />
                      ) : null}
                      {canDeactivate ? (
                        <IconButton
                          icon={m.is_active ? 'archive-outline' : 'archive-arrow-up-outline'}
                          accessibilityLabel={m.is_active ? `Desactivar ${m.full_name}` : `Reactivar ${m.full_name}`}
                          onPress={() => setToggling(m)}
                        />
                      ) : null}
                    </View>
                  </Card.Content>
                </Card>
              ))}
            </View>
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
  list: { gap: spacing.md },
  inactive: { opacity: 0.6 },
  cardRow: { flexDirection: 'row', alignItems: 'center', gap: spacing.md, flexWrap: 'wrap' },
  texts: { flex: 1, gap: spacing.xs, minWidth: 220 },
  muted: { color: colors.textMuted },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  actions: { flexDirection: 'row' },
  smallDialog: { maxWidth: 560, width: '94%', alignSelf: 'center', maxHeight: '90%' },
  scrollArea: { paddingHorizontal: 0 },
  dialogContent: { gap: spacing.md, padding: spacing.lg },
  row: { flexDirection: 'row', gap: spacing.sm, alignItems: 'center' },
  grow: { flex: 1 },
  error: { color: colors.error },
});
