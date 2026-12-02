import { zodResolver } from '@hookform/resolvers/zod';
import { useEffect, useState } from 'react';
import { useForm } from 'react-hook-form';
import { ScrollView, StyleSheet, View } from 'react-native';
import { Chip, Dialog, Portal, SegmentedButtons, Text } from 'react-native-paper';

import { Button } from '@/components/Button';
import { z } from 'zod';

import { FormTextField } from '@/components/FormTextField';
import { usePermission } from '@/contexts/AuthContext';
import { useFeedback } from '@/contexts/FeedbackContext';
import { useWorkshops } from '@/features/workshops/queries';
import { ApiError, getErrorMessage } from '@/services/api/errors';
import { colors, spacing } from '@/theme/tokens';
import type { Mechanic, SkillLevel } from '@/types/api';
import { applyFieldErrors } from '@/utils/formErrors';

import { useCandidates, useSaveMechanic, useSpecialties } from './queries';

const schema = z.object({
  full_name: z.string().trim().min(1, 'Indique o nome.'),
  phone: z.string().trim(),
  employee_code: z.string().trim(),
  hourly_cost: z
    .string()
    .trim()
    .regex(/^(\d+([.,]\d{1,2})?)?$/, 'Valor inválido (ex.: 2500 ou 2500,50).'),
  notes: z.string(),
});
type FormValues = z.infer<typeof schema>;

const EMPTY: FormValues = { full_name: '', phone: '', employee_code: '', hourly_cost: '', notes: '' };

const LEVELS: { value: SkillLevel; label: string }[] = [
  { value: 'JUNIOR', label: 'Júnior' },
  { value: 'PLENO', label: 'Pleno' },
  { value: 'SENIOR', label: 'Sénior' },
];

interface Props {
  visible: boolean;
  mechanic: Mechanic | null;
  onDismiss: () => void;
}

export function MechanicFormDialog({ visible, mechanic, onDismiss }: Props) {
  const canSeeCost = usePermission('mechanics.cost');
  const save = useSaveMechanic();
  const workshops = useWorkshops('');
  const specialties = useSpecialties();
  const candidates = useCandidates(visible && !mechanic?.user);
  const { notify } = useFeedback();
  const [workshopId, setWorkshopId] = useState<string | null>(null);
  const [userId, setUserId] = useState<string | null>(null);
  const [skills, setSkills] = useState<Record<string, SkillLevel>>({});
  const [extraErrors, setExtraErrors] = useState<{ workshop?: string; user?: string }>({});
  const [formError, setFormError] = useState<string | null>(null);
  const { control, handleSubmit, reset, setError, formState } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: EMPTY,
  });

  useEffect(() => {
    if (!visible) return;
    setFormError(null);
    setExtraErrors({});
    setWorkshopId(mechanic?.workshop.id ?? null);
    setUserId(mechanic?.user?.id ?? null);
    setSkills(Object.fromEntries((mechanic?.skills ?? []).map((s) => [s.specialty.id, s.level])));
    reset(
      mechanic
        ? {
            full_name: mechanic.full_name,
            phone: mechanic.phone,
            employee_code: mechanic.employee_code,
            hourly_cost: mechanic.hourly_cost ?? '',
            notes: mechanic.notes,
          }
        : EMPTY,
    );
  }, [visible, mechanic, reset]);

  const activeWorkshops = (workshops.data?.results ?? []).filter(
    (w) => w.is_active || w.id === workshopId,
  );
  const activeSpecialties = (specialties.data?.results ?? []).filter(
    (s) => s.is_active || s.id in skills,
  );

  const toggleSkill = (id: string) =>
    setSkills((current) => {
      const next = { ...current };
      if (id in next) delete next[id];
      else next[id] = 'PLENO';
      return next;
    });

  const onSubmit = handleSubmit(async (values) => {
    setFormError(null);
    if (!workshopId) {
      setExtraErrors({ workshop: 'Seleccione a oficina.' });
      return;
    }
    try {
      await save.mutateAsync({
        id: mechanic?.id,
        input: {
          workshop: workshopId,
          ...(mechanic?.user ? {} : { user: userId }),
          full_name: values.full_name,
          phone: values.phone,
          employee_code: values.employee_code,
          notes: values.notes,
          ...(canSeeCost
            ? { hourly_cost: values.hourly_cost ? values.hourly_cost.replace(',', '.') : null }
            : {}),
          specialties: Object.entries(skills).map(([specialty, level]) => ({ specialty, level })),
        },
      });
      notify(mechanic ? 'Mecânico actualizado.' : 'Mecânico registado.');
      onDismiss();
    } catch (error) {
      if (error instanceof ApiError && (error.fields.workshop || error.fields.user)) {
        setExtraErrors({
          workshop: error.fields.workshop ? String(error.fields.workshop) : undefined,
          user: error.fields.user ? String(error.fields.user) : undefined,
        });
        return;
      }
      if (!applyFieldErrors(error, setError)) setFormError(getErrorMessage(error));
    }
  });

  return (
    <Portal>
      <Dialog visible={visible} onDismiss={onDismiss} style={styles.dialog}>
        <Dialog.Title>{mechanic ? 'Editar mecânico' : 'Novo mecânico'}</Dialog.Title>
        <Dialog.ScrollArea style={styles.scrollArea}>
          <ScrollView contentContainerStyle={styles.form} keyboardShouldPersistTaps="handled">
            <FormTextField control={control} name="full_name" label="Nome completo" />
            <View style={styles.row}>
              <View style={styles.half}>
                <FormTextField control={control} name="phone" label="Telefone" keyboardType="phone-pad" />
              </View>
              <View style={styles.half}>
                <FormTextField control={control} name="employee_code" label="N.º de funcionário" autoCapitalize="characters" />
              </View>
            </View>

            <Text variant="labelLarge">Oficina</Text>
            <View style={styles.chips}>
              {activeWorkshops.map((w) => (
                <Chip
                  key={w.id}
                  icon="garage"
                  selected={workshopId === w.id}
                  showSelectedOverlay
                  onPress={() => {
                    setWorkshopId(w.id);
                    setExtraErrors((e) => ({ ...e, workshop: undefined }));
                  }}
                >
                  {w.name}
                </Chip>
              ))}
            </View>
            {extraErrors.workshop ? <Text style={styles.error}>{extraErrors.workshop}</Text> : null}

            <Text variant="labelLarge">Acesso à aplicação</Text>
            {mechanic?.user ? (
              <Text style={styles.muted}>
                Ligado a {mechanic.user.full_name} ({mechanic.user.email}).
              </Text>
            ) : (
              <>
                <Text style={styles.muted}>
                  Opcional: ligue a um membro da equipa (Mecânico ou Chefe de oficina) para que veja as
                  suas tarefas na app.
                </Text>
                <View style={styles.chips}>
                  <Chip selected={userId === null} showSelectedOverlay onPress={() => setUserId(null)}>
                    Sem acesso
                  </Chip>
                  {(candidates.data ?? []).map((c) => (
                    <Chip
                      key={c.user_id}
                      icon="account"
                      selected={userId === c.user_id}
                      showSelectedOverlay
                      onPress={() => setUserId(c.user_id)}
                    >
                      {c.full_name || c.email} · {c.role_label}
                    </Chip>
                  ))}
                </View>
                {extraErrors.user ? <Text style={styles.error}>{extraErrors.user}</Text> : null}
              </>
            )}

            <Text variant="labelLarge">Especialidades</Text>
            <View style={styles.chips}>
              {activeSpecialties.map((s) => (
                <Chip key={s.id} selected={s.id in skills} showSelectedOverlay onPress={() => toggleSkill(s.id)}>
                  {s.name}
                </Chip>
              ))}
            </View>
            {activeSpecialties
              .filter((s) => s.id in skills)
              .map((s) => (
                <View key={s.id} style={styles.levelRow}>
                  <Text style={styles.levelName}>{s.name}</Text>
                  <SegmentedButtons
                    style={styles.levels}
                    density="small"
                    value={skills[s.id]}
                    onValueChange={(level) => setSkills((cur) => ({ ...cur, [s.id]: level as SkillLevel }))}
                    buttons={LEVELS}
                  />
                </View>
              ))}

            {canSeeCost ? (
              <FormTextField
                control={control}
                name="hourly_cost"
                label="Custo por hora (Kz)"
                keyboardType="decimal-pad"
                hint="Interno: só gestão e financeiro vêem este valor."
              />
            ) : null}
            <FormTextField control={control} name="notes" label="Observações internas" multiline numberOfLines={3} />
          </ScrollView>
        </Dialog.ScrollArea>
        {formError ? <Text style={[styles.error, styles.footer]}>{formError}</Text> : null}
        <Dialog.Actions>
          <Button onPress={onDismiss}>Cancelar</Button>
          <Button mode="contained" onPress={() => void onSubmit()} loading={formState.isSubmitting} disabled={formState.isSubmitting}>
            Guardar
          </Button>
        </Dialog.Actions>
      </Dialog>
    </Portal>
  );
}

const styles = StyleSheet.create({
  dialog: { maxWidth: 640, width: '94%', alignSelf: 'center', maxHeight: '92%' },
  scrollArea: { paddingHorizontal: 0 },
  form: { gap: spacing.sm, padding: spacing.lg },
  row: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  half: { flexGrow: 1, flexBasis: 220 },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  levelRow: { flexDirection: 'row', alignItems: 'center', gap: spacing.md, flexWrap: 'wrap' },
  levelName: { minWidth: 140 },
  levels: { flexGrow: 1, flexBasis: 260 },
  muted: { color: colors.textMuted },
  error: { color: colors.error },
  footer: { paddingHorizontal: spacing.lg, paddingTop: spacing.sm },
});
