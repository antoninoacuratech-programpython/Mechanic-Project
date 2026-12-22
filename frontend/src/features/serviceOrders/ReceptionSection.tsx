import { useRouter } from 'expo-router';
import { useEffect, useState } from 'react';
import { ActivityIndicator, Image, StyleSheet, View } from 'react-native';
import { Text } from 'react-native-paper';

import { Chip, TextInput } from '@/components/paper';
import { Button } from '@/components/Button';
import { ConfirmDialog } from '@/components/ConfirmDialog';
import { IconButton } from '@/components/IconButton';
import { SectionCard } from '@/components/SectionCard';
import { StatusChip } from '@/components/StatusChip';
import { usePermission } from '@/contexts/AuthContext';
import { useFeedback } from '@/contexts/FeedbackContext';
import { getErrorMessage } from '@/services/api/errors';
import { colors, radius, spacing } from '@/theme/tokens';
import type { FuelLevel, ReceptionPhoto, ServiceOrderDetail } from '@/types/api';
import { formatDateTime } from '@/utils/format';
import { pickImageFile } from '@/utils/pickImage';

import {
  useReceptionPhotoUrl,
  useRemoveReceptionPhoto,
  useUpdateOrder,
  useUploadReceptionPhoto,
  useValidateReception,
} from './queries';

export const FUEL_LEVELS: { value: FuelLevel; label: string }[] = [
  { value: 'RESERVA', label: 'Reserva' },
  { value: 'QUARTER', label: '1/4' },
  { value: 'HALF', label: '1/2' },
  { value: 'THREE_QUARTERS', label: '3/4' },
  { value: 'FULL', label: 'Cheio' },
];

export function ReceptionPhotoTile({ photo, onRemove, size = 150 }: { photo: ReceptionPhoto; onRemove?: () => void; size?: number }) {
  const url = useReceptionPhotoUrl(photo.id);
  const image = { width: size, height: Math.round(size * 0.73) };
  return (
    <View style={[styles.photo, { width: size }]}>
      {url.data ? (
        <Image source={{ uri: url.data }} style={[styles.photoImage, image]} resizeMode="cover" accessibilityLabel={photo.caption || 'Fotografia'} />
      ) : (
        <View style={[styles.photoImage, image, styles.photoLoading]}>
          <ActivityIndicator />
        </View>
      )}
      <View style={styles.photoFooter}>
        <Text variant="bodySmall" numberOfLines={1} style={styles.grow}>
          {photo.caption || 'Sem legenda'}
        </Text>
        {onRemove ? <IconButton icon="delete-outline" size={18} accessibilityLabel="Remover fotografia" onPress={onRemove} /> : null}
      </View>
    </View>
  );
}

function Field({ label, value }: { label: string; value: string }) {
  return (
    <View style={styles.field}>
      <Text style={styles.label}>{label}</Text>
      <Text>{value || '—'}</Text>
    </View>
  );
}

/**
 * Recepção do veículo: reclamação do cliente, estado à entrada e fotografias.
 * Editável até ser validada; depois fica como registo e a ficha pode ser impressa.
 */
export function ReceptionSection({ order }: { order: ServiceOrderDetail }) {
  const router = useRouter();
  const { notify, notifyError } = useFeedback();
  const canManage = usePermission('service_orders.manage');
  const update = useUpdateOrder();
  const validate = useValidateReception();
  const upload = useUploadReceptionPhoto(order.id);
  const removePhoto = useRemoveReceptionPhoto();
  const validated = Boolean(order.reception_validated_at);
  const editable = canManage && !validated && order.status !== 'CANCELADA';

  const [complaint, setComplaint] = useState(order.customer_complaint);
  const [fuel, setFuel] = useState<FuelLevel | ''>(order.fuel_level);
  const [condition, setCondition] = useState(order.condition_notes);
  const [belongings, setBelongings] = useState(order.belongings);
  const [caption, setCaption] = useState('');
  const [confirming, setConfirming] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setComplaint(order.customer_complaint);
    setFuel(order.fuel_level);
    setCondition(order.condition_notes);
    setBelongings(order.belongings);
  }, [order.customer_complaint, order.fuel_level, order.condition_notes, order.belongings]);

  const dirty =
    complaint !== order.customer_complaint ||
    fuel !== order.fuel_level ||
    condition !== order.condition_notes ||
    belongings !== order.belongings;

  const save = async () => {
    setError(null);
    try {
      await update.mutateAsync({
        id: order.id,
        input: { customer_complaint: complaint, fuel_level: fuel, condition_notes: condition, belongings },
      });
      notify('Recepção guardada.');
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  const addPhoto = async () => {
    const file = await pickImageFile();
    if (!file) return;
    try {
      await upload.mutateAsync({ file, name: file.name, caption });
      setCaption('');
      notify('Fotografia adicionada.');
    } catch (err) {
      notifyError(err);
    }
  };

  const confirmValidation = async () => {
    try {
      await validate.mutateAsync(order.id);
      setConfirming(false);
      notify('Recepção validada.');
    } catch (err) {
      setConfirming(false);
      notifyError(err);
    }
  };

  return (
    <SectionCard title="Recepção do veículo" icon="clipboard-check" tag={validated ? 'Validada' : 'Por validar'}>
      <View style={styles.body}>
        {editable ? (
          <View style={styles.form}>
            <TextInput mode="outlined" label="Reclamação do cliente *" multiline value={complaint} onChangeText={setComplaint} />
            <Text style={styles.label}>Nível de combustível</Text>
            <View style={styles.chips}>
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
            {error ? <Text style={styles.error}>{error}</Text> : null}
            {dirty ? (
              <View style={styles.row}>
                <Button mode="contained" loading={update.isPending} onPress={() => void save()}>
                  Guardar recepção
                </Button>
              </View>
            ) : null}
          </View>
        ) : (
          <View style={styles.fields}>
            <Field label="Reclamação do cliente" value={order.customer_complaint} />
            <Field label="Combustível" value={order.fuel_level_label} />
            <Field label="Estado do veículo" value={order.condition_notes} />
            <Field label="Objectos deixados" value={order.belongings} />
          </View>
        )}

        <Text style={styles.label}>Fotografias do estado ({order.reception_photos.length})</Text>
        <View style={styles.photos}>
          {order.reception_photos.map((photo) => (
            <ReceptionPhotoTile
              key={photo.id}
              photo={photo}
              onRemove={editable ? () => removePhoto.mutateAsync(photo.id).catch(notifyError) : undefined}
            />
          ))}
          {order.reception_photos.length === 0 ? <Text style={styles.muted}>Sem fotografias.</Text> : null}
        </View>
        {editable ? (
          <View style={styles.row}>
            <TextInput dense mode="outlined" label="Legenda (opcional)" value={caption} onChangeText={setCaption} style={styles.grow} />
            <Button mode="outlined" icon="camera" loading={upload.isPending} onPress={() => void addPhoto()}>
              Adicionar fotografia
            </Button>
          </View>
        ) : null}

        <View style={styles.footer}>
          {validated ? (
            <StatusChip
              label={`Validada${order.reception_validated_by ? ` por ${order.reception_validated_by}` : ''} em ${formatDateTime(order.reception_validated_at)}`}
              tone="success"
            />
          ) : (
            <Text style={styles.muted}>Depois de validada, a recepção não pode ser alterada.</Text>
          )}
          <View style={styles.row}>
            <Button mode="outlined" icon="printer" onPress={() => router.push(`/ficha/${order.id}`)}>
              Ficha de recepção
            </Button>
            {editable ? (
              <Button mode="contained" icon="check" disabled={dirty || !order.customer_complaint.trim()} onPress={() => setConfirming(true)}>
                Validar recepção
              </Button>
            ) : null}
          </View>
        </View>
      </View>
      <ConfirmDialog
        visible={confirming}
        title="Validar recepção"
        message={`Confirma os dados de entrada e as ${order.reception_photos.length} fotografia(s)? Depois de validada, a recepção não pode ser alterada.`}
        confirmLabel="Validar"
        loading={validate.isPending}
        onConfirm={() => void confirmValidation()}
        onDismiss={() => setConfirming(false)}
      />
    </SectionCard>
  );
}

const styles = StyleSheet.create({
  body: { gap: spacing.md },
  form: { gap: spacing.sm },
  fields: { gap: spacing.sm },
  field: { gap: 2 },
  label: { color: colors.textMuted, fontSize: 12 },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  row: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: spacing.sm },
  footer: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', justifyContent: 'space-between', gap: spacing.sm },
  photos: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  photo: { borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, overflow: 'hidden' },
  photoImage: { backgroundColor: colors.background },
  photoLoading: { alignItems: 'center', justifyContent: 'center' },
  photoFooter: { flexDirection: 'row', alignItems: 'center', paddingLeft: spacing.sm },
  grow: { flex: 1 },
  muted: { color: colors.textMuted },
  error: { color: colors.error },
});
