import { zodResolver } from '@hookform/resolvers/zod';
import { useEffect, useState } from 'react';
import { useForm } from 'react-hook-form';
import { ScrollView, StyleSheet, View } from 'react-native';
import { Portal, Text } from 'react-native-paper';

import { Chip, Dialog } from '@/components/paper';
import { Button } from '@/components/Button';
import { z } from 'zod';

import { FormTextField } from '@/components/FormTextField';
import { useFeedback } from '@/contexts/FeedbackContext';
import { CustomerPicker } from '@/features/customers/CustomerPicker';
import { ApiError, getErrorMessage } from '@/services/api/errors';
import { colors, spacing, statusColors } from '@/theme/tokens';
import type { CustomerRef, FuelType, Vehicle } from '@/types/api';
import { applyFieldErrors } from '@/utils/formErrors';

import { useRecordMileage, useSaveVehicle, useTransferVehicle } from './queries';

export const FUEL_OPTIONS: { value: FuelType; label: string }[] = [
  { value: 'GASOLINA', label: 'Gasolina' },
  { value: 'GASOLEO', label: 'Gasóleo' },
  { value: 'HIBRIDO', label: 'Híbrido' },
  { value: 'ELECTRICO', label: 'Eléctrico' },
  { value: 'GPL', label: 'GPL' },
  { value: 'OUTRO', label: 'Outro' },
];

const digits = (message: string) => z.string().trim().regex(/^\d*$/, message);

const vehicleSchema = z.object({
  plate: z.string().trim().min(1, 'Indique a matrícula.'),
  make: z.string().trim().min(1, 'Indique a marca.'),
  model: z.string().trim(),
  year: digits('Ano inválido.'),
  color: z.string().trim(),
  vin: z.string().trim(),
  fuel_type: z.string(),
  current_mileage: digits('Quilometragem inválida.'),
  notes: z.string(),
});
type VehicleValues = z.infer<typeof vehicleSchema>;

const EMPTY: VehicleValues = {
  plate: '',
  make: '',
  model: '',
  year: '',
  color: '',
  vin: '',
  fuel_type: '',
  current_mileage: '',
  notes: '',
};

const dialogStyle = { maxWidth: 600, width: '94%', alignSelf: 'center', maxHeight: '92%' } as const;

interface FormProps {
  visible: boolean;
  vehicle: Vehicle | null;
  presetCustomer?: CustomerRef | null;
  onDismiss: () => void;
  onSaved?: (vehicle: Vehicle) => void;
}

export function VehicleFormDialog({ visible, vehicle, presetCustomer, onDismiss, onSaved }: FormProps) {
  const save = useSaveVehicle();
  const { notify } = useFeedback();
  const [customer, setCustomer] = useState<CustomerRef | null>(null);
  const [customerError, setCustomerError] = useState<string | undefined>();
  const [formError, setFormError] = useState<string | null>(null);
  const { control, handleSubmit, reset, setError, setValue, watch, formState } = useForm<VehicleValues>({
    resolver: zodResolver(vehicleSchema),
    defaultValues: EMPTY,
  });
  const fuel = watch('fuel_type');

  useEffect(() => {
    if (!visible) return;
    setFormError(null);
    setCustomerError(undefined);
    setCustomer(vehicle?.customer ?? presetCustomer ?? null);
    reset(
      vehicle
        ? {
            ...EMPTY,
            plate: vehicle.plate,
            make: vehicle.make,
            model: vehicle.model,
            year: vehicle.year ? String(vehicle.year) : '',
            color: vehicle.color,
            vin: vehicle.vin,
            fuel_type: vehicle.fuel_type,
            notes: vehicle.notes,
          }
        : EMPTY,
    );
  }, [visible, vehicle, presetCustomer, reset]);

  const onSubmit = handleSubmit(async (values) => {
    setFormError(null);
    if (!vehicle && !customer) {
      setCustomerError('Seleccione o proprietário.');
      return;
    }
    const base = {
      plate: values.plate,
      make: values.make,
      model: values.model,
      year: values.year ? Number(values.year) : null,
      color: values.color,
      vin: values.vin,
      fuel_type: values.fuel_type as FuelType | '',
      notes: values.notes,
    };
    try {
      const saved = await save.mutateAsync(
        vehicle
          ? { id: vehicle.id, input: base }
          : {
              input: {
                ...base,
                customer: customer!.id,
                current_mileage: values.current_mileage ? Number(values.current_mileage) : 0,
              },
            },
      );
      notify(vehicle ? 'Veículo actualizado.' : 'Veículo registado.');
      onSaved?.(saved);
      onDismiss();
    } catch (error) {
      if (error instanceof ApiError && error.fields.customer) {
        setCustomerError(String(error.fields.customer));
        return;
      }
      if (!applyFieldErrors(error, setError)) setFormError(getErrorMessage(error));
    }
  });

  return (
    <Portal>
      <Dialog visible={visible} onDismiss={onDismiss} style={dialogStyle}>
        <Dialog.Title>{vehicle ? 'Editar veículo' : 'Novo veículo'}</Dialog.Title>
        <Dialog.ScrollArea style={styles.scrollArea}>
          <ScrollView contentContainerStyle={styles.form} keyboardShouldPersistTaps="handled">
            {vehicle ? (
              <Text style={styles.muted}>
                Proprietário: {vehicle.customer.name}. Para mudar de proprietário use “Transferir”.
              </Text>
            ) : (
              <CustomerPicker
                label="Proprietário"
                value={customer}
                onChange={(c) => {
                  setCustomer(c);
                  setCustomerError(undefined);
                }}
                error={customerError}
              />
            )}
            <View style={styles.row}>
              <View style={styles.half}>
                <FormTextField control={control} name="plate" label="Matrícula" autoCapitalize="characters" placeholder="LD-12-34-AB" />
              </View>
              <View style={styles.half}>
                <FormTextField control={control} name="make" label="Marca" placeholder="Toyota" />
              </View>
            </View>
            <View style={styles.row}>
              <View style={styles.half}>
                <FormTextField control={control} name="model" label="Modelo" placeholder="Hilux" />
              </View>
              <View style={styles.half}>
                <FormTextField control={control} name="year" label="Ano" keyboardType="number-pad" />
              </View>
            </View>
            <View style={styles.row}>
              <View style={styles.half}>
                <FormTextField control={control} name="color" label="Cor" />
              </View>
              <View style={styles.half}>
                <FormTextField control={control} name="vin" label="N.º de chassis (VIN)" autoCapitalize="characters" />
              </View>
            </View>
            <Text variant="labelLarge">Combustível</Text>
            <View style={styles.chips}>
              {FUEL_OPTIONS.map((option) => (
                <Chip
                  key={option.value}
                  selected={fuel === option.value}
                  showSelectedOverlay
                  onPress={() => setValue('fuel_type', fuel === option.value ? '' : option.value)}
                >
                  {option.label}
                </Chip>
              ))}
            </View>
            {!vehicle ? (
              <FormTextField control={control} name="current_mileage" label="Quilometragem actual (km)" keyboardType="number-pad" />
            ) : null}
            <FormTextField control={control} name="notes" label="Observações" multiline numberOfLines={3} />
            {formError ? <Text style={styles.error}>{formError}</Text> : null}
          </ScrollView>
        </Dialog.ScrollArea>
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

interface VehicleActionProps {
  vehicle: Vehicle | null;
  onDismiss: () => void;
}

export function TransferDialog({ vehicle, onDismiss }: VehicleActionProps) {
  const transfer = useTransferVehicle();
  const { notify } = useFeedback();
  const [customer, setCustomer] = useState<CustomerRef | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setCustomer(null);
    setError(null);
  }, [vehicle]);

  const confirm = async () => {
    if (!vehicle || !customer) return;
    try {
      await transfer.mutateAsync({ id: vehicle.id, customer: customer.id });
      notify(`Veículo transferido para ${customer.name}.`);
      onDismiss();
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  return (
    <Portal>
      <Dialog visible={vehicle !== null} onDismiss={onDismiss} style={dialogStyle}>
        <Dialog.Title>Transferir {vehicle?.plate}</Dialog.Title>
        <Dialog.Content style={styles.form}>
          <Text style={styles.muted}>
            Proprietário actual: {vehicle?.customer.name}. O histórico de proprietários é mantido.
          </Text>
          <CustomerPicker label="Novo proprietário" value={customer} onChange={setCustomer} excludeId={vehicle?.customer.id} />
          {error ? <Text style={styles.error}>{error}</Text> : null}
        </Dialog.Content>
        <Dialog.Actions>
          <Button onPress={onDismiss}>Cancelar</Button>
          <Button mode="contained" disabled={!customer || transfer.isPending} loading={transfer.isPending} onPress={() => void confirm()}>
            Transferir
          </Button>
        </Dialog.Actions>
      </Dialog>
    </Portal>
  );
}

const mileageSchema = z.object({
  value: z.string().trim().regex(/^\d+$/, 'Indique a quilometragem em km.'),
  override_reason: z.string().trim(),
});
type MileageValues = z.infer<typeof mileageSchema>;

export function MileageDialog({ vehicle, onDismiss }: VehicleActionProps) {
  const record = useRecordMileage();
  const { notify } = useFeedback();
  const [needsReason, setNeedsReason] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const { control, handleSubmit, reset, setError, formState } = useForm<MileageValues>({
    resolver: zodResolver(mileageSchema),
    defaultValues: { value: '', override_reason: '' },
  });

  useEffect(() => {
    setNeedsReason(false);
    setFormError(null);
    reset({ value: '', override_reason: '' });
  }, [vehicle, reset]);

  const onSubmit = handleSubmit(async (values) => {
    if (!vehicle) return;
    setFormError(null);
    try {
      await record.mutateAsync({ id: vehicle.id, value: Number(values.value), reason: values.override_reason });
      notify('Quilometragem registada.');
      onDismiss();
    } catch (error) {
      // Valor inferior ao actual: o backend exige uma justificação.
      if (error instanceof ApiError && error.code === 'MILEAGE_DECREASE_REQUIRES_REASON') {
        setNeedsReason(true);
        setError('override_reason', { type: 'server', message: error.message });
        return;
      }
      if (!applyFieldErrors(error, setError)) setFormError(getErrorMessage(error));
    }
  });

  return (
    <Portal>
      <Dialog visible={vehicle !== null} onDismiss={onDismiss} style={dialogStyle}>
        <Dialog.Title>Registar quilometragem</Dialog.Title>
        <Dialog.Content style={styles.form}>
          <Text style={styles.muted}>
            {vehicle?.plate} · actual: {vehicle?.current_mileage.toLocaleString('pt-PT')} km
          </Text>
          <FormTextField control={control} name="value" label="Nova leitura (km)" keyboardType="number-pad" />
          {needsReason ? (
            <View style={styles.warning}>
              <Text style={styles.warningText}>
                A leitura é inferior à actual. Indique o motivo (ex.: troca do painel, erro anterior).
              </Text>
              <FormTextField control={control} name="override_reason" label="Motivo" />
            </View>
          ) : null}
          {formError ? <Text style={styles.error}>{formError}</Text> : null}
        </Dialog.Content>
        <Dialog.Actions>
          <Button onPress={onDismiss}>Cancelar</Button>
          <Button mode="contained" onPress={() => void onSubmit()} loading={formState.isSubmitting} disabled={formState.isSubmitting}>
            Registar
          </Button>
        </Dialog.Actions>
      </Dialog>
    </Portal>
  );
}

const styles = StyleSheet.create({
  scrollArea: { paddingHorizontal: 0 },
  form: { gap: spacing.sm, padding: spacing.lg },
  row: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  half: { flexGrow: 1, flexBasis: 220 },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  muted: { color: colors.textMuted },
  warning: { backgroundColor: statusColors.warning.background, padding: spacing.md, borderRadius: 8, gap: spacing.sm },
  warningText: { color: statusColors.warning.text },
  error: { color: colors.error },
});
