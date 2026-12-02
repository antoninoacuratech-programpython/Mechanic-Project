import { zodResolver } from '@hookform/resolvers/zod';
import { useEffect, useState } from 'react';
import { Controller, useForm } from 'react-hook-form';
import { ScrollView, StyleSheet, View } from 'react-native';
import { Checkbox, Dialog, Portal, Text } from 'react-native-paper';

import { Button } from '@/components/Button';
import { z } from 'zod';

import { FormTextField } from '@/components/FormTextField';
import { useFeedback } from '@/contexts/FeedbackContext';
import { getErrorMessage } from '@/services/api/errors';
import { colors, spacing } from '@/theme/tokens';
import type { Workshop } from '@/types/api';
import { applyFieldErrors } from '@/utils/formErrors';

import { useSaveWorkshop } from './queries';

const schema = z.object({
  name: z.string().trim().min(1, 'Indique o nome.'),
  code: z
    .string()
    .trim()
    .toUpperCase()
    .regex(/^[A-Z0-9]{2,10}$/, '2 a 10 letras ou algarismos, sem espaços (ex.: LDA).'),
  address: z.string().trim(),
  province: z.string().trim(),
  municipality: z.string().trim(),
  phone: z.string().trim(),
  email: z.union([z.literal(''), z.string().trim().email('E-mail inválido.')]),
  is_headquarters: z.boolean(),
});
type FormValues = z.infer<typeof schema>;

const EMPTY: FormValues = {
  name: '',
  code: '',
  address: '',
  province: 'Luanda',
  municipality: '',
  phone: '',
  email: '',
  is_headquarters: false,
};

interface Props {
  visible: boolean;
  workshop: Workshop | null;
  onDismiss: () => void;
}

export function WorkshopFormDialog({ visible, workshop, onDismiss }: Props) {
  const save = useSaveWorkshop();
  const { notify } = useFeedback();
  const [formError, setFormError] = useState<string | null>(null);
  const { control, handleSubmit, reset, setError, formState } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: EMPTY,
  });

  useEffect(() => {
    if (visible) {
      setFormError(null);
      reset(workshop ? { ...EMPTY, ...workshop } : EMPTY);
    }
  }, [visible, workshop, reset]);

  const onSubmit = handleSubmit(async (values) => {
    setFormError(null);
    try {
      // Só envia "sede" quando marcada: a sede muda-se marcando outra oficina.
      const { is_headquarters, ...rest } = values;
      await save.mutateAsync({
        id: workshop?.id,
        input: is_headquarters ? { ...rest, is_headquarters } : rest,
      });
      notify(workshop ? 'Oficina actualizada.' : 'Oficina criada.');
      onDismiss();
    } catch (error) {
      if (!applyFieldErrors(error, setError)) setFormError(getErrorMessage(error));
    }
  });

  return (
    <Portal>
      <Dialog visible={visible} onDismiss={onDismiss} style={styles.dialog}>
        <Dialog.Title>{workshop ? 'Editar oficina' : 'Nova oficina'}</Dialog.Title>
        <Dialog.ScrollArea style={styles.scrollArea}>
          <ScrollView contentContainerStyle={styles.form} keyboardShouldPersistTaps="handled">
            <FormTextField control={control} name="name" label="Nome" />
            <FormTextField
              control={control}
              name="code"
              label="Código"
              autoCapitalize="characters"
              hint="Prefixo dos documentos (ex.: LDA-2026-000123)."
            />
            <FormTextField control={control} name="address" label="Morada" />
            <View style={styles.row}>
              <View style={styles.half}>
                <FormTextField control={control} name="province" label="Província" />
              </View>
              <View style={styles.half}>
                <FormTextField control={control} name="municipality" label="Município" />
              </View>
            </View>
            <View style={styles.row}>
              <View style={styles.half}>
                <FormTextField control={control} name="phone" label="Telefone" keyboardType="phone-pad" />
              </View>
              <View style={styles.half}>
                <FormTextField
                  control={control}
                  name="email"
                  label="E-mail"
                  keyboardType="email-address"
                  autoCapitalize="none"
                />
              </View>
            </View>
            <Controller
              control={control}
              name="is_headquarters"
              render={({ field: { value, onChange } }) => (
                <Checkbox.Item
                  label={
                    workshop?.is_headquarters
                      ? 'Esta oficina é a sede (para mudar, marque outra oficina como sede)'
                      : 'Sede da empresa (substitui a sede actual)'
                  }
                  status={value ? 'checked' : 'unchecked'}
                  disabled={workshop?.is_headquarters}
                  onPress={() => onChange(!value)}
                  position="leading"
                  labelStyle={styles.checkboxLabel}
                />
              )}
            />
            {formError ? <Text style={styles.error}>{formError}</Text> : null}
          </ScrollView>
        </Dialog.ScrollArea>
        <Dialog.Actions>
          <Button onPress={onDismiss}>Cancelar</Button>
          <Button
            mode="contained"
            onPress={() => void onSubmit()}
            loading={formState.isSubmitting}
            disabled={formState.isSubmitting}
          >
            Guardar
          </Button>
        </Dialog.Actions>
      </Dialog>
    </Portal>
  );
}

const styles = StyleSheet.create({
  dialog: { maxWidth: 560, width: '92%', alignSelf: 'center', maxHeight: '90%' },
  scrollArea: { paddingHorizontal: 0 },
  form: { gap: spacing.sm, padding: spacing.lg },
  row: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  half: { flexGrow: 1, flexBasis: 200 },
  checkboxLabel: { textAlign: 'left' },
  error: { color: colors.error },
});
