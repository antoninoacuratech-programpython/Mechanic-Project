import { useEffect, useState } from 'react';
import { ScrollView, StyleSheet, View } from 'react-native';
import { Checkbox, Dialog, Divider, Portal, Switch, Text } from 'react-native-paper';

import { Button } from '@/components/Button';

import { LoadingState } from '@/components/LoadingState';
import { RoleRadioGroup } from '@/components/RoleRadioGroup';
import { useFeedback } from '@/contexts/FeedbackContext';
import { useWorkshops } from '@/features/workshops/queries';
import { getErrorMessage } from '@/services/api/errors';
import { colors, spacing } from '@/theme/tokens';
import type { StaffRole, TeamMember } from '@/types/api';

import { useMemberWorkshops, useSetMemberWorkshops, useUpdateMember } from './queries';

interface Props {
  member: TeamMember | null;
  onDismiss: () => void;
}

/** Perfil, acesso global e oficinas atribuídas de um membro. */
export function MemberDialog({ member, onDismiss }: Props) {
  const update = useUpdateMember();
  const saveWorkshops = useSetMemberWorkshops();
  const workshops = useWorkshops();
  const assigned = useMemberWorkshops(member?.id ?? null);
  const { notify } = useFeedback();
  const [role, setRole] = useState<StaffRole>('MECHANIC');
  const [allWorkshops, setAllWorkshops] = useState(false);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [formError, setFormError] = useState<string | null>(null);

  useEffect(() => {
    if (member) {
      setRole(member.role);
      setAllWorkshops(member.all_workshops);
      setFormError(null);
    }
  }, [member]);

  useEffect(() => {
    if (assigned.data) setSelected(new Set(assigned.data.map((w) => w.id)));
  }, [assigned.data]);

  const toggle = (id: string) =>
    setSelected((current) => {
      const next = new Set(current);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });

  const save = async () => {
    if (!member) return;
    setFormError(null);
    try {
      const changes: { role?: StaffRole; all_workshops?: boolean } = {};
      if (role !== member.role) changes.role = role;
      if (allWorkshops !== member.all_workshops) changes.all_workshops = allWorkshops;
      if (Object.keys(changes).length) await update.mutateAsync({ id: member.id, ...changes });
      if (!allWorkshops) {
        await saveWorkshops.mutateAsync({ id: member.id, workshopIds: [...selected] });
      }
      notify('Membro actualizado.');
      onDismiss();
    } catch (error) {
      setFormError(getErrorMessage(error));
    }
  };

  const saving = update.isPending || saveWorkshops.isPending;

  return (
    <Portal>
      <Dialog visible={member !== null} onDismiss={onDismiss} style={styles.dialog}>
        <Dialog.Title>{member?.user.full_name}</Dialog.Title>
        <Dialog.ScrollArea style={styles.scrollArea}>
          <ScrollView contentContainerStyle={styles.form}>
            <Text variant="labelLarge">Perfil</Text>
            <RoleRadioGroup value={role} onChange={setRole} />
            <Divider />
            <View style={styles.switchRow}>
              <Text variant="bodyLarge" style={styles.flex}>
                Acesso a todas as oficinas
              </Text>
              <Switch value={allWorkshops} onValueChange={setAllWorkshops} />
            </View>
            {!allWorkshops ? (
              <>
                <Text variant="labelLarge">Oficinas atribuídas</Text>
                {workshops.isPending || assigned.isPending ? (
                  <LoadingState />
                ) : workshops.data?.results.length ? (
                  workshops.data.results
                    .filter((w) => w.is_active)
                    .map((workshop) => (
                      <Checkbox.Item
                        key={workshop.id}
                        label={`${workshop.name} (${workshop.code})`}
                        status={selected.has(workshop.id) ? 'checked' : 'unchecked'}
                        onPress={() => toggle(workshop.id)}
                        position="leading"
                        labelStyle={styles.left}
                      />
                    ))
                ) : (
                  <Text style={styles.muted}>Ainda não há oficinas activas.</Text>
                )}
              </>
            ) : null}
            {formError ? <Text style={styles.error}>{formError}</Text> : null}
          </ScrollView>
        </Dialog.ScrollArea>
        <Dialog.Actions>
          <Button onPress={onDismiss}>Cancelar</Button>
          <Button mode="contained" onPress={() => void save()} loading={saving} disabled={saving}>
            Guardar
          </Button>
        </Dialog.Actions>
      </Dialog>
    </Portal>
  );
}

const styles = StyleSheet.create({
  dialog: { maxWidth: 520, width: '92%', alignSelf: 'center', maxHeight: '90%' },
  scrollArea: { paddingHorizontal: 0 },
  form: { gap: spacing.sm, padding: spacing.lg },
  switchRow: { flexDirection: 'row', alignItems: 'center', gap: spacing.md },
  flex: { flex: 1 },
  left: { textAlign: 'left' },
  muted: { color: colors.textMuted },
  error: { color: colors.error },
});
