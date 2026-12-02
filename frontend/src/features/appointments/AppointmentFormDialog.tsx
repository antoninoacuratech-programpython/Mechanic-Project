import { useEffect, useState } from 'react';
import { ScrollView, StyleSheet, View } from 'react-native';
import { Chip, Dialog, Portal, Text, TextInput } from 'react-native-paper';

import { Button } from '@/components/Button';

import { useFeedback } from '@/contexts/FeedbackContext';
import { CustomerPicker } from '@/features/customers/CustomerPicker';
import { useMechanics } from '@/features/mechanics/queries';
import { useVehicles } from '@/features/vehicles/queries';
import { useWorkshops } from '@/features/workshops/queries';
import { ApiError, getErrorMessage } from '@/services/api/errors';
import { colors, spacing, statusColors } from '@/theme/tokens';
import type { Appointment, AppointmentConflict, CustomerRef } from '@/types/api';
import { combineLocal, dayKey, formatTime } from '@/utils/calendar';

import { useSaveAppointment } from './queries';

const DURATIONS = [30, 60, 90, 120, 180, 240];

function describeConflict(conflict: AppointmentConflict): string {
  if (conflict.type === 'ABSENCE') return 'O responsável tem uma ausência registada neste período.';
  if (conflict.type === 'OUTSIDE_SCHEDULE') return 'Fora do horário de trabalho do responsável.';
  const start = conflict.start_at ? formatTime(new Date(conflict.start_at)) : '';
  const end = conflict.end_at ? formatTime(new Date(conflict.end_at)) : '';
  return `Já tem ${conflict.vehicle ?? 'outro veículo'} das ${start} às ${end}.`;
}

interface Props {
  visible: boolean;
  appointment: Appointment | null;
  /** Data proposta para um agendamento novo (ex.: dia seleccionado na agenda). */
  defaultDate?: Date;
  onDismiss: () => void;
}

export function AppointmentFormDialog({ visible, appointment, defaultDate, onDismiss }: Props) {
  const save = useSaveAppointment();
  const { notify } = useFeedback();
  const workshops = useWorkshops('');
  const [workshopId, setWorkshopId] = useState<string | null>(null);
  const [customer, setCustomer] = useState<CustomerRef | null>(null);
  const [vehicleId, setVehicleId] = useState<string | null>(null);
  const [mechanicId, setMechanicId] = useState<string | null>(null);
  const [service, setService] = useState('');
  const [date, setDate] = useState('');
  const [time, setTime] = useState('08:00');
  const [duration, setDuration] = useState(60);
  const [notes, setNotes] = useState('');
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [conflicts, setConflicts] = useState<AppointmentConflict[] | null>(null);

  const vehicles = useVehicles({ customer: customer?.id, is_active: true }, Boolean(customer));
  const mechanics = useMechanics({ workshop: workshopId ?? undefined, is_active: true });
  const activeWorkshops = (workshops.data?.results ?? []).filter((w) => w.is_active);

  useEffect(() => {
    if (!visible) return;
    setErrors({});
    setConflicts(null);
    if (appointment) {
      const start = new Date(appointment.start_at);
      setWorkshopId(appointment.workshop.id);
      setCustomer(appointment.customer);
      setVehicleId(appointment.vehicle.id);
      setMechanicId(appointment.assigned_mechanic?.id ?? null);
      setService(appointment.service);
      setDate(dayKey(start));
      setTime(formatTime(start));
      setDuration(Math.round((new Date(appointment.end_at).getTime() - start.getTime()) / 60000));
      setNotes(appointment.notes);
    } else {
      setWorkshopId(null);
      setCustomer(null);
      setVehicleId(null);
      setMechanicId(null);
      setService('');
      setDate(dayKey(defaultDate ?? new Date()));
      setTime('08:00');
      setDuration(60);
      setNotes('');
    }
  }, [visible, appointment, defaultDate]);

  // Uma oficina única é escolhida automaticamente.
  useEffect(() => {
    if (visible && !workshopId && activeWorkshops.length === 1) setWorkshopId(activeWorkshops[0].id);
  }, [visible, workshopId, activeWorkshops]);

  const submit = async (confirm: boolean) => {
    const next: Record<string, string> = {};
    if (!workshopId) next.workshop = 'Seleccione a oficina.';
    if (!customer) next.customer = 'Seleccione o cliente.';
    if (!vehicleId) next.vehicle = 'Seleccione o veículo.';
    if (!service.trim()) next.service = 'Indique o serviço.';
    const start = combineLocal(date, time);
    if (!start) next.when = 'Data AAAA-MM-DD e hora HH:MM.';
    if (!Number.isFinite(duration) || duration <= 0) next.when = 'Duração inválida.';
    setErrors(next);
    if (Object.keys(next).length || !start) return;
    const end = new Date(start.getTime() + duration * 60000);
    try {
      await save.mutateAsync({
        id: appointment?.id,
        input: {
          workshop: workshopId!,
          customer: customer!.id,
          vehicle: vehicleId!,
          assigned_mechanic: mechanicId,
          service: service.trim(),
          start_at: start.toISOString(),
          end_at: end.toISOString(),
          notes,
          confirm_conflicts: confirm,
        },
      });
      notify(appointment ? 'Agendamento actualizado.' : 'Agendamento criado.');
      onDismiss();
    } catch (error) {
      if (error instanceof ApiError && error.code === 'APPOINTMENT_CONFLICTS') {
        setConflicts((error.details.conflicts as AppointmentConflict[]) ?? []);
        return;
      }
      if (error instanceof ApiError && Object.keys(error.fields).length) {
        setErrors(Object.fromEntries(Object.entries(error.fields).map(([k, v]) => [k, String(v)])));
        return;
      }
      setErrors({ form: getErrorMessage(error) });
    }
  };

  const errorText = (key: string) => (errors[key] ? <Text style={styles.error}>{errors[key]}</Text> : null);

  return (
    <Portal>
      <Dialog visible={visible} onDismiss={onDismiss} style={styles.dialog}>
        <Dialog.Title>{appointment ? 'Editar agendamento' : 'Novo agendamento'}</Dialog.Title>
        <Dialog.ScrollArea style={styles.scrollArea}>
          <ScrollView contentContainerStyle={styles.form} keyboardShouldPersistTaps="handled">
            {activeWorkshops.length > 1 ? (
              <>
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
                        setMechanicId(null);
                      }}
                    >
                      {w.name}
                    </Chip>
                  ))}
                </View>
                {errorText('workshop')}
              </>
            ) : null}

            <CustomerPicker
              label="Cliente"
              value={customer}
              onChange={(c) => {
                setCustomer(c);
                setVehicleId(null);
              }}
              error={errors.customer}
            />
            {customer ? (
              <>
                <Text variant="labelLarge">Veículo</Text>
                <View style={styles.chips}>
                  {(vehicles.data?.results ?? []).map((v) => (
                    <Chip
                      key={v.id}
                      icon="car"
                      selected={vehicleId === v.id}
                      showSelectedOverlay
                      onPress={() => setVehicleId(v.id)}
                    >
                      {v.plate} · {v.make} {v.model}
                    </Chip>
                  ))}
                  {vehicles.data && vehicles.data.results.length === 0 ? (
                    <Text style={styles.muted}>Este cliente não tem veículos activos. Registe-o primeiro em Veículos.</Text>
                  ) : null}
                </View>
                {errorText('vehicle')}
              </>
            ) : null}

            <TextInput mode="outlined" label="Serviço (ex.: revisão, travões, diagnóstico)" value={service} onChangeText={setService} />
            {errorText('service')}

            <View style={styles.row}>
              <TextInput mode="outlined" label="Data (AAAA-MM-DD)" value={date} onChangeText={setDate} style={styles.grow} />
              <TextInput mode="outlined" label="Hora" value={time} onChangeText={setTime} style={styles.time} />
            </View>
            <Text variant="labelLarge">Duração</Text>
            <View style={styles.chips}>
              {DURATIONS.map((minutes) => (
                <Chip key={minutes} compact selected={duration === minutes} showSelectedOverlay onPress={() => setDuration(minutes)}>
                  {minutes < 60 ? `${minutes} min` : `${minutes / 60} h`.replace('.5', ',5')}
                </Chip>
              ))}
            </View>
            {errorText('when')}
            {errorText('start_at')}
            {errorText('end_at')}

            {workshopId ? (
              <>
                <Text variant="labelLarge">Responsável</Text>
                <View style={styles.chips}>
                  <Chip selected={mechanicId === null} showSelectedOverlay onPress={() => setMechanicId(null)}>
                    Por atribuir
                  </Chip>
                  {(mechanics.data?.results ?? []).map((m) => (
                    <Chip key={m.id} icon="account-wrench" selected={mechanicId === m.id} showSelectedOverlay onPress={() => setMechanicId(m.id)}>
                      {m.full_name}
                    </Chip>
                  ))}
                </View>
                {errorText('assigned_mechanic')}
              </>
            ) : null}

            <TextInput mode="outlined" label="Observações" value={notes} onChangeText={setNotes} multiline numberOfLines={2} />
          </ScrollView>
        </Dialog.ScrollArea>
        {conflicts || errors.form ? (
          <View style={styles.footer}>
            {conflicts ? (
              <View style={styles.warning}>
                {conflicts.map((c, i) => (
                  <Text key={i} style={styles.warningText}>
                    • {describeConflict(c)}
                  </Text>
                ))}
                <Button mode="contained" loading={save.isPending} onPress={() => void submit(true)}>
                  Agendar mesmo assim
                </Button>
              </View>
            ) : null}
            {errorText('form')}
          </View>
        ) : null}
        <Dialog.Actions>
          <Button onPress={onDismiss}>Cancelar</Button>
          <Button mode="contained" loading={save.isPending} disabled={save.isPending} onPress={() => void submit(false)}>
            Guardar
          </Button>
        </Dialog.Actions>
      </Dialog>
    </Portal>
  );
}

const styles = StyleSheet.create({
  dialog: { maxWidth: 640, width: '94%', alignSelf: 'center', maxHeight: '94%' },
  scrollArea: { paddingHorizontal: 0 },
  form: { gap: spacing.sm, padding: spacing.lg },
  row: { flexDirection: 'row', gap: spacing.sm, flexWrap: 'wrap' },
  grow: { flexGrow: 1, flexBasis: 180 },
  time: { width: 110 },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  muted: { color: colors.textMuted },
  error: { color: colors.error },
  footer: { paddingHorizontal: spacing.lg, paddingTop: spacing.md, gap: spacing.sm },
  warning: { backgroundColor: statusColors.warning.background, padding: spacing.md, borderRadius: 8, gap: spacing.sm },
  warningText: { color: statusColors.warning.text },
});
