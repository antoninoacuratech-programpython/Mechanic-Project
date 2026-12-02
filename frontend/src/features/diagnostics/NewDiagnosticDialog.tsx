import { useRouter } from 'expo-router';
import { useEffect, useState } from 'react';
import { ScrollView, StyleSheet, View } from 'react-native';
import { Chip, Dialog, Portal, Text, TextInput } from 'react-native-paper';

import { Button } from '@/components/Button';

import { useFeedback } from '@/contexts/FeedbackContext';
import { CustomerPicker } from '@/features/customers/CustomerPicker';
import { useVehicles } from '@/features/vehicles/queries';
import { useWorkshops } from '@/features/workshops/queries';
import { ApiError, getErrorMessage } from '@/services/api/errors';
import { colors, spacing, statusColors } from '@/theme/tokens';
import type { Appointment, CustomerRef } from '@/types/api';

import { useCreateDiagnostic } from './queries';

interface Props {
  visible: boolean;
  /** Abrir a partir de um agendamento (RF-APP-05): cliente, veículo e técnico vêm dele. */
  appointment?: Appointment | null;
  onDismiss: () => void;
}

export function NewDiagnosticDialog({ visible, appointment, onDismiss }: Props) {
  const router = useRouter();
  const create = useCreateDiagnostic();
  const { notify } = useFeedback();
  const workshops = useWorkshops('');
  const [workshopId, setWorkshopId] = useState<string | null>(null);
  const [customer, setCustomer] = useState<CustomerRef | null>(null);
  const [vehicleId, setVehicleId] = useState<string | null>(null);
  const [mileage, setMileage] = useState('');
  const [complaint, setComplaint] = useState('');
  const [symptoms, setSymptoms] = useState('');
  const [needsReason, setNeedsReason] = useState<number | null>(null);
  const [reason, setReason] = useState('');
  const [errors, setErrors] = useState<Record<string, string>>({});

  const vehicles = useVehicles(
    { customer: customer?.id, is_active: true },
    Boolean(customer) && !appointment,
  );
  const activeWorkshops = (workshops.data?.results ?? []).filter((w) => w.is_active);
  const selectedVehicle = vehicles.data?.results.find((v) => v.id === vehicleId);

  useEffect(() => {
    if (!visible) return;
    setWorkshopId(null);
    setCustomer(null);
    setVehicleId(null);
    setMileage('');
    setComplaint(appointment?.service ?? '');
    setSymptoms('');
    setNeedsReason(null);
    setReason('');
    setErrors({});
  }, [visible, appointment]);

  useEffect(() => {
    if (visible && !workshopId && activeWorkshops.length === 1) setWorkshopId(activeWorkshops[0].id);
  }, [visible, workshopId, activeWorkshops]);

  const submit = async () => {
    const next: Record<string, string> = {};
    if (!appointment) {
      if (!workshopId) next.workshop = 'Seleccione a oficina.';
      if (!customer) next.customer = 'Seleccione o cliente.';
      if (!vehicleId) next.vehicle = 'Seleccione o veículo.';
    }
    if (!/^\d+$/.test(mileage.trim())) next.mileage_in = 'Indique a quilometragem em km.';
    if (!complaint.trim()) next.customer_complaint = 'Descreva a reclamação do cliente.';
    if (needsReason !== null && !reason.trim()) next.reason = 'Indique o motivo.';
    setErrors(next);
    if (Object.keys(next).length) return;
    try {
      const detail = await create.mutateAsync({
        ...(appointment
          ? { appointment: appointment.id }
          : { workshop: workshopId!, customer: customer!.id, vehicle: vehicleId! }),
        mileage_in: Number(mileage),
        mileage_override_reason: reason.trim() || undefined,
        customer_complaint: complaint.trim(),
        symptoms: symptoms
          .split('\n')
          .map((s) => s.trim())
          .filter(Boolean),
      });
      notify('Diagnóstico aberto.');
      onDismiss();
      router.push(`/diagnostics/${detail.id}`);
    } catch (error) {
      if (error instanceof ApiError && error.code === 'MILEAGE_DECREASE_REQUIRES_REASON') {
        setNeedsReason(Number(error.details.current ?? 0));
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
        <Dialog.Title>Recepção técnica</Dialog.Title>
        <Dialog.ScrollArea style={styles.scrollArea}>
          <ScrollView contentContainerStyle={styles.form} keyboardShouldPersistTaps="handled">
            {appointment ? (
              <View style={styles.summary}>
                <Text variant="titleMedium">
                  {appointment.vehicle.plate} · {appointment.vehicle.make} {appointment.vehicle.model}
                </Text>
                <Text style={styles.muted}>
                  {appointment.customer.name} · agendamento: {appointment.service}
                </Text>
              </View>
            ) : (
              <>
                {activeWorkshops.length > 1 ? (
                  <>
                    <Text variant="labelLarge">Oficina</Text>
                    <View style={styles.chips}>
                      {activeWorkshops.map((w) => (
                        <Chip key={w.id} icon="garage" selected={workshopId === w.id} showSelectedOverlay onPress={() => setWorkshopId(w.id)}>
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
                          onPress={() => {
                            setVehicleId(v.id);
                            setNeedsReason(null);
                          }}
                        >
                          {v.plate} · {v.make} {v.model}
                        </Chip>
                      ))}
                    </View>
                    {errorText('vehicle')}
                  </>
                ) : null}
              </>
            )}

            <TextInput
              mode="outlined"
              label="Quilometragem de entrada (km)"
              keyboardType="number-pad"
              value={mileage}
              onChangeText={(v) => {
                setMileage(v);
                setNeedsReason(null);
              }}
              placeholder={selectedVehicle ? `Última: ${selectedVehicle.current_mileage.toLocaleString('pt-PT')} km` : undefined}
            />
            {errorText('mileage_in')}
            {needsReason !== null ? (
              <View style={styles.warning}>
                <Text style={styles.warningText}>
                  A leitura é inferior à última registada ({needsReason.toLocaleString('pt-PT')} km).
                  Indique o motivo (ex.: painel substituído).
                </Text>
                <TextInput mode="outlined" dense label="Motivo" value={reason} onChangeText={setReason} />
                {errorText('reason')}
              </View>
            ) : null}
            <TextInput
              mode="outlined"
              label="Reclamação do cliente"
              value={complaint}
              onChangeText={setComplaint}
              multiline
              numberOfLines={3}
            />
            {errorText('customer_complaint')}
            <TextInput
              mode="outlined"
              label="Sintomas (um por linha)"
              value={symptoms}
              onChangeText={setSymptoms}
              multiline
              numberOfLines={3}
              placeholder={'Ex.: chiadeira ao travar\nvibração a 80 km/h'}
            />
            {errorText('form')}
          </ScrollView>
        </Dialog.ScrollArea>
        <Dialog.Actions>
          <Button onPress={onDismiss}>Cancelar</Button>
          <Button mode="contained" icon="clipboard-pulse-outline" loading={create.isPending} disabled={create.isPending} onPress={() => void submit()}>
            Abrir diagnóstico
          </Button>
        </Dialog.Actions>
      </Dialog>
    </Portal>
  );
}

const styles = StyleSheet.create({
  dialog: { maxWidth: 620, width: '94%', alignSelf: 'center', maxHeight: '94%' },
  scrollArea: { paddingHorizontal: 0 },
  form: { gap: spacing.sm, padding: spacing.lg },
  summary: { gap: spacing.xs, paddingBottom: spacing.sm },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  muted: { color: colors.textMuted },
  error: { color: colors.error },
  warning: { backgroundColor: statusColors.warning.background, padding: spacing.md, borderRadius: 8, gap: spacing.sm },
  warningText: { color: statusColors.warning.text },
});
