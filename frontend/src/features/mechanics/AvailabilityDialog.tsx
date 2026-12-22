import { useEffect, useState } from 'react';
import { ScrollView, StyleSheet, View } from 'react-native';
import { Portal, Text } from 'react-native-paper';

import { SegmentedButtons } from '@/components/SegmentedButtons';
import { Dialog, TextInput } from '@/components/paper';
import { Button } from '@/components/Button';

import { IconButton } from '@/components/IconButton';
import { QueryState } from '@/components/QueryState';
import { usePermission } from '@/contexts/AuthContext';
import { useFeedback } from '@/contexts/FeedbackContext';
import { getErrorMessage } from '@/services/api/errors';
import { colors, spacing } from '@/theme/tokens';
import type { Mechanic, ScheduleSlot } from '@/types/api';

import { useAbsences, useAddAbsence, useRemoveAbsence, useSaveSchedule, useSchedule } from './queries';

export const WEEKDAYS = ['Segunda', 'Terça', 'Quarta', 'Quinta', 'Sexta', 'Sábado', 'Domingo'];
const TIME = /^([01]\d|2[0-3]):[0-5]\d$/;
const DATE = /^\d{4}-\d{2}-\d{2}$/;

type Period = { start: string; end: string };
type Week = Period[][];

function toWeek(slots: ScheduleSlot[]): Week {
  const week: Week = WEEKDAYS.map(() => []);
  for (const slot of slots) {
    week[slot.weekday].push({ start: slot.start_time.slice(0, 5), end: slot.end_time.slice(0, 5) });
  }
  return week;
}

function ScheduleEditor({ mechanic, canEdit }: { mechanic: Mechanic; canEdit: boolean }) {
  const schedule = useSchedule(mechanic.id);
  const save = useSaveSchedule();
  const { notify } = useFeedback();
  const [week, setWeek] = useState<Week>(() => WEEKDAYS.map(() => []));
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (schedule.data) setWeek(toWeek(schedule.data));
  }, [schedule.data]);

  const update = (day: number, index: number, field: keyof Period, value: string) =>
    setWeek((cur) => cur.map((periods, d) => (d !== day ? periods : periods.map((p, i) => (i === index ? { ...p, [field]: value } : p)))));
  const add = (day: number) =>
    setWeek((cur) => cur.map((periods, d) => (d === day ? [...periods, { start: '08:00', end: '17:00' }] : periods)));
  const remove = (day: number, index: number) =>
    setWeek((cur) => cur.map((periods, d) => (d === day ? periods.filter((_, i) => i !== index) : periods)));
  const copyMondayToWeekdays = () => setWeek((cur) => cur.map((periods, d) => (d >= 1 && d <= 4 ? cur[0].map((p) => ({ ...p })) : periods)));

  const submit = async () => {
    setError(null);
    const slots: ScheduleSlot[] = week.flatMap((periods, weekday) =>
      periods.map((p) => ({ weekday, start_time: p.start, end_time: p.end })),
    );
    if (slots.some((s) => !TIME.test(s.start_time) || !TIME.test(s.end_time))) {
      setError('Use horas no formato HH:MM (ex.: 08:00).');
      return;
    }
    try {
      await save.mutateAsync({ id: mechanic.id, slots });
      notify('Horário guardado.');
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  return (
    <QueryState query={schedule} loadingMessage="A carregar horário…">
      {() => (
        <View style={styles.section}>
          <Text style={styles.muted}>
            Sem períodos definidos, o mecânico é considerado disponível em qualquer hora (excepto ausências).
          </Text>
          {WEEKDAYS.map((label, day) => (
            <View key={label} style={styles.dayRow}>
              <Text style={styles.dayLabel}>{label}</Text>
              <View style={styles.periods}>
                {week[day].length === 0 ? <Text style={styles.muted}>Folga</Text> : null}
                {week[day].map((period, index) => (
                  <View key={index} style={styles.period}>
                    <TextInput dense mode="outlined" value={period.start} editable={canEdit} onChangeText={(v) => update(day, index, 'start', v)} style={styles.time} accessibilityLabel={`${label} início`} />
                    <Text>–</Text>
                    <TextInput dense mode="outlined" value={period.end} editable={canEdit} onChangeText={(v) => update(day, index, 'end', v)} style={styles.time} accessibilityLabel={`${label} fim`} />
                    {canEdit ? <IconButton icon="close" size={18} accessibilityLabel="Remover período" onPress={() => remove(day, index)} /> : null}
                  </View>
                ))}
              </View>
              {canEdit ? <IconButton icon="plus" size={18} accessibilityLabel={`Adicionar período a ${label}`} onPress={() => add(day)} /> : null}
            </View>
          ))}
          {error ? <Text style={styles.error}>{error}</Text> : null}
          {canEdit ? (
            <View style={styles.actions}>
              <Button onPress={copyMondayToWeekdays}>Copiar segunda para terça–sexta</Button>
              <Button mode="contained" loading={save.isPending} disabled={save.isPending} onPress={() => void submit()}>
                Guardar horário
              </Button>
            </View>
          ) : null}
        </View>
      )}
    </QueryState>
  );
}

function formatRange(startIso: string, endIso: string) {
  const fmt = (iso: string) =>
    new Date(iso).toLocaleString('pt-PT', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' });
  return `${fmt(startIso)} → ${fmt(endIso)}`;
}

function AbsencesEditor({ mechanic, canEdit }: { mechanic: Mechanic; canEdit: boolean }) {
  const absences = useAbsences(mechanic.id);
  const add = useAddAbsence();
  const remove = useRemoveAbsence();
  const { notify, notifyError } = useFeedback();
  const today = new Date().toISOString().slice(0, 10);
  const [form, setForm] = useState({ startDate: today, startTime: '08:00', endDate: today, endTime: '17:00', reason: '' });
  const [error, setError] = useState<string | null>(null);
  const set = (key: keyof typeof form) => (value: string) => setForm((f) => ({ ...f, [key]: value }));

  const submit = async () => {
    setError(null);
    if (!DATE.test(form.startDate) || !DATE.test(form.endDate) || !TIME.test(form.startTime) || !TIME.test(form.endTime)) {
      setError('Datas no formato AAAA-MM-DD e horas HH:MM.');
      return;
    }
    // Hora local do dispositivo (a empresa trabalha em Africa/Luanda).
    const start = new Date(`${form.startDate}T${form.startTime}`);
    const end = new Date(`${form.endDate}T${form.endTime}`);
    try {
      await add.mutateAsync({ mechanic: mechanic.id, start_at: start.toISOString(), end_at: end.toISOString(), reason: form.reason });
      notify('Ausência registada.');
      setForm((f) => ({ ...f, reason: '' }));
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  return (
    <View style={styles.section}>
      {canEdit && mechanic.is_active ? (
        <View style={styles.absenceForm}>
          <TextInput dense mode="outlined" label="Início (data)" value={form.startDate} onChangeText={set('startDate')} style={styles.grow} />
          <TextInput dense mode="outlined" label="Hora" value={form.startTime} onChangeText={set('startTime')} style={styles.time} />
          <TextInput dense mode="outlined" label="Fim (data)" value={form.endDate} onChangeText={set('endDate')} style={styles.grow} />
          <TextInput dense mode="outlined" label="Hora" value={form.endTime} onChangeText={set('endTime')} style={styles.time} />
          <TextInput dense mode="outlined" label="Motivo (ex.: férias, doença)" value={form.reason} onChangeText={set('reason')} style={styles.reason} />
          <Button mode="outlined" icon="plus" loading={add.isPending} disabled={add.isPending} onPress={() => void submit()}>
            Registar ausência
          </Button>
        </View>
      ) : null}
      {error ? <Text style={styles.error}>{error}</Text> : null}
      <QueryState query={absences} loadingMessage="A carregar ausências…">
        {(page) =>
          page.results.length === 0 ? (
            <Text style={styles.muted}>Sem ausências registadas.</Text>
          ) : (
            <View style={styles.section}>
              {page.results.map((a) => (
                <View key={a.id} style={styles.absenceRow}>
                  <Text style={styles.grow}>
                    {formatRange(a.start_at, a.end_at)}
                    {a.reason ? ` · ${a.reason}` : ''}
                  </Text>
                  {canEdit ? (
                    <IconButton icon="delete-outline" accessibilityLabel="Remover ausência" onPress={() => remove.mutateAsync(a.id).catch(notifyError)} />
                  ) : null}
                </View>
              ))}
            </View>
          )
        }
      </QueryState>
    </View>
  );
}

interface Props {
  mechanic: Mechanic | null;
  onDismiss: () => void;
}

/** Disponibilidade do mecânico: horário semanal e ausências. */
export function AvailabilityDialog({ mechanic, onDismiss }: Props) {
  const canEditSchedule = usePermission('mechanics.manage');
  const canEditAbsences = usePermission('mechanics.absences');
  const [tab, setTab] = useState<'schedule' | 'absences'>('schedule');

  useEffect(() => setTab('schedule'), [mechanic]);
  if (!mechanic) return null;

  return (
    <Portal>
      <Dialog visible onDismiss={onDismiss} style={styles.dialog}>
        <Dialog.Title>Disponibilidade — {mechanic.full_name}</Dialog.Title>
        <Dialog.ScrollArea style={styles.scrollArea}>
          <ScrollView contentContainerStyle={styles.content}>
            <SegmentedButtons
              value={tab}
              onValueChange={(v) => setTab(v as typeof tab)}
              buttons={[
                { value: 'schedule', label: 'Horário semanal', icon: 'calendar-clock' },
                { value: 'absences', label: 'Ausências', icon: 'calendar-remove-outline' },
              ]}
            />
            {tab === 'schedule' ? (
              <ScheduleEditor mechanic={mechanic} canEdit={canEditSchedule} />
            ) : (
              <AbsencesEditor mechanic={mechanic} canEdit={canEditAbsences} />
            )}
          </ScrollView>
        </Dialog.ScrollArea>
        <Dialog.Actions>
          <Button onPress={onDismiss}>Fechar</Button>
        </Dialog.Actions>
      </Dialog>
    </Portal>
  );
}

const styles = StyleSheet.create({
  dialog: { maxWidth: 720, width: '96%', alignSelf: 'center', maxHeight: '94%' },
  scrollArea: { paddingHorizontal: 0 },
  content: { gap: spacing.md, padding: spacing.lg },
  section: { gap: spacing.sm },
  dayRow: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm, flexWrap: 'wrap' },
  dayLabel: { width: 72, fontWeight: '600' },
  periods: { flex: 1, flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm, alignItems: 'center' },
  period: { flexDirection: 'row', alignItems: 'center', gap: spacing.xs },
  time: { width: 84 },
  actions: { flexDirection: 'row', justifyContent: 'flex-end', flexWrap: 'wrap', gap: spacing.sm },
  absenceForm: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm, alignItems: 'center' },
  absenceRow: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm },
  grow: { flexGrow: 1, flexBasis: 140 },
  reason: { flexGrow: 2, flexBasis: 240 },
  muted: { color: colors.textMuted },
  error: { color: colors.error },
});
