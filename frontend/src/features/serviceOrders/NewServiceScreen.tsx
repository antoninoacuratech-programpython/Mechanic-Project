import { useRouter } from 'expo-router';
import { useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { Text } from 'react-native-paper';

import { SegmentedButtons } from '@/components/SegmentedButtons';
import { Chip, TextInput } from '@/components/paper';
import { Button } from '@/components/Button';
import { PageHeader } from '@/components/PageHeader';
import { QueryState } from '@/components/QueryState';
import { Screen } from '@/components/Screen';
import { SectionCard } from '@/components/SectionCard';
import { usePermission } from '@/contexts/AuthContext';
import { useFeedback } from '@/contexts/FeedbackContext';
import { CustomerFormDialog } from '@/features/customers/CustomerFormDialog';
import { CustomerPicker } from '@/features/customers/CustomerPicker';
import { useVehicles } from '@/features/vehicles/queries';
import { VehicleFormDialog } from '@/features/vehicles/VehicleDialogs';
import { ApiError, getErrorMessage } from '@/services/api/errors';
import { colors, spacing, statusColors } from '@/theme/tokens';
import type { CustomerRef, FuelLevel, Priority } from '@/types/api';

import { useCreateOrder } from './queries';
import { FUEL_LEVELS } from './ReceptionSection';

const PRIORITIES: { value: Priority; label: string }[] = [
  { value: 'BAIXA', label: 'Baixa' },
  { value: 'NORMAL', label: 'Normal' },
  { value: 'ALTA', label: 'Alta' },
  { value: 'URGENTE', label: 'Urgente' },
];

/**
 * Novo atendimento: cliente → veículo → entrada, numa só página. Abre a OS e
 * segue para o detalhe, onde se juntam fotografias e se valida a recepção.
 */
export function NewServiceScreen() {
  const router = useRouter();
  const { notify } = useFeedback();
  const create = useCreateOrder();
  const canAddCustomer = usePermission('customers.manage');
  const canAddVehicle = usePermission('vehicles.manage');

  const [customer, setCustomer] = useState<CustomerRef | null>(null);
  const [chosenVehicle, setChosenVehicle] = useState<string | null>(null);
  const [mileage, setMileage] = useState('');
  const [complaint, setComplaint] = useState('');
  const [fuel, setFuel] = useState<FuelLevel | ''>('');
  const [condition, setCondition] = useState('');
  const [belongings, setBelongings] = useState('');
  const [priority, setPriority] = useState<Priority>('NORMAL');
  /** Preenchido só quando a quilometragem é inferior à última registada. */
  const [reason, setReason] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [addingCustomer, setAddingCustomer] = useState(false);
  const [addingVehicle, setAddingVehicle] = useState(false);

  const vehicles = useVehicles({ customer: customer?.id, is_active: true }, Boolean(customer));
  const options = customer ? (vehicles.data?.results ?? []) : [];
  // Um só veículo: fica logo escolhido.
  const vehicleId = chosenVehicle ?? (options.length === 1 ? options[0].id : null);
  const vehicle = options.find((v) => v.id === vehicleId);

  const chooseCustomer = (next: CustomerRef | null) => {
    setCustomer(next);
    setChosenVehicle(null);
    setReason(null);
  };
  const chooseVehicle = (id: string) => {
    setChosenVehicle(id);
    setReason(null);
  };

  const missing = [
    !customer && 'cliente',
    !vehicleId && 'veículo',
    !/^\d+$/.test(mileage.trim()) && 'quilometragem',
    !complaint.trim() && 'reclamação do cliente',
    reason !== null && !reason.trim() && 'motivo da quilometragem',
  ].filter(Boolean);

  const submit = async () => {
    if (!customer || !vehicleId || missing.length > 0) return;
    setError(null);
    try {
      const order = await create.mutateAsync({
        customer: customer.id,
        vehicle: vehicleId,
        mileage_in: Number(mileage),
        mileage_override_reason: reason ?? undefined,
        priority,
        customer_complaint: complaint,
        fuel_level: fuel,
        condition_notes: condition,
        belongings,
      });
      notify(`Atendimento aberto: ${order.number}.`);
      router.replace(`/orders/${order.id}`);
    } catch (err) {
      if (err instanceof ApiError && err.code === 'MILEAGE_DECREASE_REQUIRES_REASON') {
        setReason('');
        return;
      }
      setError(getErrorMessage(err));
    }
  };

  return (
    <Screen>
      <PageHeader title="Novo atendimento" subtitle="Cliente, veículo e dados de entrada." />

      <SectionCard title="1. Cliente" icon="user">
        <View style={styles.body}>
          <CustomerPicker label="Quem trouxe o veículo?" value={customer} onChange={chooseCustomer} />
          {!customer && canAddCustomer ? (
            <View style={styles.row}>
              <Button mode="outlined" icon="account-plus-outline" onPress={() => setAddingCustomer(true)}>
                Novo cliente
              </Button>
            </View>
          ) : null}
        </View>
      </SectionCard>

      <SectionCard title="2. Veículo" icon="car">
        {customer ? (
          <View style={styles.body}>
            <QueryState query={vehicles} loadingMessage="A carregar veículos…">
              {() =>
                options.length === 0 ? (
                  <Text style={styles.muted}>Este cliente ainda não tem veículos registados.</Text>
                ) : (
                  <View style={styles.row}>
                    {options.map((v) => (
                      <Chip key={v.id} icon="car" selected={vehicleId === v.id} showSelectedOverlay onPress={() => chooseVehicle(v.id)}>
                        {v.plate} · {v.make} {v.model}
                      </Chip>
                    ))}
                  </View>
                )
              }
            </QueryState>
            {canAddVehicle ? (
              <View style={styles.row}>
                <Button mode="outlined" icon="plus" onPress={() => setAddingVehicle(true)}>
                  Novo veículo
                </Button>
              </View>
            ) : null}
          </View>
        ) : (
          <Text style={styles.muted}>Escolha primeiro o cliente.</Text>
        )}
      </SectionCard>

      <SectionCard title="3. Entrada na oficina" icon="clipboard-list">
        <View style={styles.body}>
          <TextInput
            mode="outlined"
            label="Quilometragem de entrada (km) *"
            keyboardType="number-pad"
            value={mileage}
            onChangeText={(value) => {
              setMileage(value);
              setReason(null);
            }}
          />
          {vehicle ? <Text style={styles.muted}>Última registada: {vehicle.current_mileage.toLocaleString('pt-PT')} km</Text> : null}
          {reason !== null ? (
            <View style={styles.warning}>
              <Text style={styles.warningText}>A leitura é inferior à última registada. Indique o motivo.</Text>
              <TextInput dense mode="outlined" label="Motivo" value={reason} onChangeText={setReason} />
            </View>
          ) : null}
          <TextInput mode="outlined" label="Reclamação do cliente *" multiline value={complaint} onChangeText={setComplaint} />
          <Text style={styles.label}>Nível de combustível</Text>
          <View style={styles.row}>
            {FUEL_LEVELS.map((level) => (
              <Chip
                key={level.value}
                selected={fuel === level.value}
                showSelectedOverlay
                onPress={() => setFuel(fuel === level.value ? '' : level.value)}
              >
                {level.label}
              </Chip>
            ))}
          </View>
          <TextInput mode="outlined" label="Estado do veículo (riscos, amolgadelas, avarias visíveis)" multiline value={condition} onChangeText={setCondition} />
          <TextInput mode="outlined" label="Objectos deixados no veículo" multiline value={belongings} onChangeText={setBelongings} />
          <Text style={styles.label}>Prioridade</Text>
          <SegmentedButtons value={priority} onValueChange={(value) => setPriority(value as Priority)} buttons={PRIORITIES} />
        </View>
      </SectionCard>

      {error ? <Text style={styles.error}>{error}</Text> : null}
      <View style={styles.footer}>
        <Text style={styles.muted}>
          {missing.length > 0 ? `Falta indicar: ${missing.join(', ')}.` : 'As fotografias juntam-se no passo seguinte.'}
        </Text>
        <Button mode="contained" icon="check" disabled={missing.length > 0 || create.isPending} loading={create.isPending} onPress={() => void submit()}>
          Abrir atendimento
        </Button>
      </View>

      <CustomerFormDialog
        visible={addingCustomer}
        customer={null}
        onDismiss={() => setAddingCustomer(false)}
        onSaved={(saved) => chooseCustomer({ id: saved.id, name: saved.name, phone: saved.phone })}
      />
      <VehicleFormDialog
        visible={addingVehicle}
        vehicle={null}
        presetCustomer={customer}
        onDismiss={() => setAddingVehicle(false)}
        onSaved={(saved) => {
          // O proprietário pode ter sido trocado no formulário do veículo.
          setCustomer(saved.customer);
          chooseVehicle(saved.id);
        }}
      />
    </Screen>
  );
}

const styles = StyleSheet.create({
  body: { gap: spacing.md },
  row: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: spacing.sm },
  footer: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', justifyContent: 'space-between', gap: spacing.md },
  label: { color: colors.textMuted, fontSize: 12 },
  muted: { color: colors.textMuted },
  error: { color: colors.error },
  warning: { backgroundColor: statusColors.warning.background, padding: spacing.md, borderRadius: 8, gap: spacing.sm },
  warningText: { color: statusColors.warning.text },
});
