import { useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { Card, IconButton, Searchbar, Text } from 'react-native-paper';

import { Button } from '@/components/Button';

import { ConfirmDialog } from '@/components/ConfirmDialog';
import { EmptyState } from '@/components/EmptyState';
import { PageHeader } from '@/components/PageHeader';
import { QueryState } from '@/components/QueryState';
import { Screen } from '@/components/Screen';
import { StatusChip } from '@/components/StatusChip';
import { usePermission } from '@/contexts/AuthContext';
import { useFeedback } from '@/contexts/FeedbackContext';
import { useDebouncedValue } from '@/hooks/useDebouncedValue';
import { colors, spacing } from '@/theme/tokens';
import type { Workshop } from '@/types/api';

import { useSetWorkshopActive, useWorkshops } from './queries';
import { WorkshopFormDialog } from './WorkshopFormDialog';

export function WorkshopsScreen() {
  const canManage = usePermission('workshops.manage');
  const [search, setSearch] = useState('');
  const workshops = useWorkshops(useDebouncedValue(search));
  const setActive = useSetWorkshopActive();
  const { notify, notifyError } = useFeedback();
  const [editing, setEditing] = useState<Workshop | null>(null);
  const [formOpen, setFormOpen] = useState(false);
  const [toggling, setToggling] = useState<Workshop | null>(null);

  const openForm = (workshop: Workshop | null) => {
    setEditing(workshop);
    setFormOpen(true);
  };

  const confirmToggle = async () => {
    if (!toggling) return;
    try {
      await setActive.mutateAsync({ id: toggling.id, active: !toggling.is_active });
      notify(toggling.is_active ? 'Oficina desactivada.' : 'Oficina reactivada.');
    } catch (error) {
      notifyError(error);
    } finally {
      setToggling(null);
    }
  };

  return (
    <Screen>
      <PageHeader
        title="Oficinas"
        subtitle="Filiais da empresa. A sede define o endereço principal."
        actions={
          canManage ? (
            <Button mode="contained" icon="plus" onPress={() => openForm(null)}>
              Nova oficina
            </Button>
          ) : null
        }
      />
      <Searchbar placeholder="Pesquisar por nome, código ou município" value={search} onChangeText={setSearch} />
      <QueryState query={workshops} loadingMessage="A carregar oficinas…">
        {(page) =>
          page.results.length === 0 ? (
            <EmptyState
              icon="garage-variant"
              title={search ? 'Nenhuma oficina encontrada' : 'Ainda não há oficinas'}
              description={
                canManage && !search ? 'Crie a primeira oficina: será a sede da empresa.' : undefined
              }
            />
          ) : (
            <View style={styles.list}>
              {page.results.map((workshop) => (
                <Card key={workshop.id} mode="outlined" style={!workshop.is_active && styles.inactive}>
                  <Card.Content style={styles.cardContent}>
                    <View style={styles.cardTexts}>
                      <View style={styles.titleRow}>
                        <Text variant="titleMedium">{workshop.name}</Text>
                        <Text style={styles.code}>{workshop.code}</Text>
                      </View>
                      <Text style={styles.muted}>
                        {[workshop.municipality, workshop.province].filter(Boolean).join(', ') || 'Sem localização'}
                        {workshop.phone ? ` · ${workshop.phone}` : ''}
                      </Text>
                      <View style={styles.chips}>
                        {workshop.is_headquarters ? <StatusChip label="Sede" tone="info" /> : null}
                        <StatusChip
                          label={workshop.is_active ? 'Activa' : 'Desactivada'}
                          tone={workshop.is_active ? 'success' : 'danger'}
                        />
                      </View>
                    </View>
                    {canManage ? (
                      <View style={styles.actions}>
                        <IconButton
                          icon="pencil-outline"
                          accessibilityLabel={`Editar ${workshop.name}`}
                          onPress={() => openForm(workshop)}
                        />
                        <IconButton
                          icon={workshop.is_active ? 'pause-circle-outline' : 'play-circle-outline'}
                          accessibilityLabel={
                            workshop.is_active ? `Desactivar ${workshop.name}` : `Reactivar ${workshop.name}`
                          }
                          onPress={() => setToggling(workshop)}
                        />
                      </View>
                    ) : null}
                  </Card.Content>
                </Card>
              ))}
              <Text style={styles.muted}>
                {page.count} {page.count === 1 ? 'oficina' : 'oficinas'}
              </Text>
            </View>
          )
        }
      </QueryState>
      <WorkshopFormDialog visible={formOpen} workshop={editing} onDismiss={() => setFormOpen(false)} />
      <ConfirmDialog
        visible={toggling !== null}
        title={toggling?.is_active ? 'Desactivar oficina' : 'Reactivar oficina'}
        message={
          toggling?.is_active
            ? `A oficina ${toggling.name} deixa de estar disponível. Os dados são mantidos.`
            : `A oficina ${toggling?.name ?? ''} volta a contar para o limite do plano.`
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
  list: { gap: spacing.md },
  inactive: { opacity: 0.7 },
  cardContent: { flexDirection: 'row', alignItems: 'center', gap: spacing.md },
  cardTexts: { flex: 1, gap: spacing.xs },
  titleRow: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm, flexWrap: 'wrap' },
  code: { color: colors.orange700, fontWeight: '700' },
  muted: { color: colors.textMuted },
  chips: { flexDirection: 'row', gap: spacing.sm, flexWrap: 'wrap' },
  actions: { flexDirection: 'row' },
});
