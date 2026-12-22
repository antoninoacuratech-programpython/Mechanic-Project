import { zodResolver } from '@hookform/resolvers/zod';
import { useEffect, useState } from 'react';
import { Controller, useForm } from 'react-hook-form';
import { ScrollView, StyleSheet, View } from 'react-native';
import { Portal, Switch, Text } from 'react-native-paper';

import { SegmentedButtons } from '@/components/SegmentedButtons';
import { Dialog } from '@/components/paper';
import { Button } from '@/components/Button';
import { z } from 'zod';

import { FormTextField } from '@/components/FormTextField';
import { useFeedback } from '@/contexts/FeedbackContext';
import { ApiError, getErrorMessage } from '@/services/api/errors';
import { colors, spacing, statusColors } from '@/theme/tokens';
import type { Customer, CustomerType } from '@/types/api';
import { applyFieldErrors } from '@/utils/formErrors';

import { useSaveCustomer } from './queries';

const schema = z.object({
  customer_type: z.custom<CustomerType>(),
  name: z.string().trim().min(1, 'Indique o nome.'),
  phone: z.string().trim(),
  email: z.union([z.literal(''), z.string().trim().email('E-mail inválido.')]),
  nif: z.string().trim(),
  id_document_number: z.string().trim(),
  address: z.string().trim(),
  notes: z.string(),
  marketing_consent: z.boolean(),
});
type FormValues = z.infer<typeof schema>;

const EMPTY: FormValues = {
  customer_type: 'INDIVIDUAL',
  name: '',
  phone: '',
  email: '',
  nif: '',
  id_document_number: '',
  address: '',
  notes: '',
  marketing_consent: false,
};

interface Props {
  visible: boolean;
  customer: Customer | null;
  onDismiss: () => void;
  onSaved?: (customer: Customer) => void;
}

export function CustomerFormDialog({ visible, customer, onDismiss, onSaved }: Props) {
  const save = useSaveCustomer();
  const { notify } = useFeedback();
  const [formError, setFormError] = useState<string | null>(null);
  const [duplicateOf, setDuplicateOf] = useState<string | null>(null);
  const { control, handleSubmit, reset, setError, formState, watch } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: EMPTY,
  });
  const isCompany = watch('customer_type') === 'COMPANY';

  useEffect(() => {
    if (!visible) return;
    setFormError(null);
    setDuplicateOf(null);
    reset(customer ? { ...EMPTY, ...customer } : EMPTY);
  }, [visible, customer, reset]);

  const submit = (confirmDuplicate: boolean) =>
    handleSubmit(async (values) => {
      setFormError(null);
      try {
        const saved = await save.mutateAsync({
          id: customer?.id,
          input: { ...values, confirm_duplicate: confirmDuplicate },
        });
        notify(customer ? 'Cliente actualizado.' : 'Cliente registado.');
        onSaved?.(saved);
        onDismiss();
      } catch (error) {
        // Telefone já usado por outro cliente: pede confirmação explícita.
        if (error instanceof ApiError && error.code === 'POSSIBLE_DUPLICATE_CUSTOMER') {
          setDuplicateOf(String(error.details.customer_name ?? 'outro cliente'));
          return;
        }
        if (!applyFieldErrors(error, setError)) setFormError(getErrorMessage(error));
      }
    })();

  return (
    <Portal>
      <Dialog visible={visible} onDismiss={onDismiss} style={styles.dialog}>
        <Dialog.Title>{customer ? 'Editar cliente' : 'Novo cliente'}</Dialog.Title>
        <Dialog.ScrollArea style={styles.scrollArea}>
          <ScrollView contentContainerStyle={styles.form} keyboardShouldPersistTaps="handled">
            <Controller
              control={control}
              name="customer_type"
              render={({ field }) => (
                <SegmentedButtons
                  value={field.value}
                  onValueChange={field.onChange}
                  buttons={[
                    { value: 'INDIVIDUAL', label: 'Particular', icon: 'account' },
                    { value: 'COMPANY', label: 'Empresa', icon: 'domain' },
                  ]}
                />
              )}
            />
            <FormTextField control={control} name="name" label={isCompany ? 'Nome da empresa' : 'Nome completo'} />
            <View style={styles.row}>
              <View style={styles.half}>
                <FormTextField control={control} name="phone" label="Telefone" keyboardType="phone-pad" placeholder="923 456 789" />
              </View>
              <View style={styles.half}>
                <FormTextField control={control} name="email" label="E-mail" keyboardType="email-address" autoCapitalize="none" />
              </View>
            </View>
            <View style={styles.row}>
              <View style={styles.half}>
                <FormTextField control={control} name="nif" label="NIF" autoCapitalize="characters" />
              </View>
              {!isCompany ? (
                <View style={styles.half}>
                  <FormTextField control={control} name="id_document_number" label="N.º do BI / documento" />
                </View>
              ) : null}
            </View>
            <FormTextField control={control} name="address" label="Morada" />
            <FormTextField control={control} name="notes" label="Observações internas" multiline numberOfLines={3} hint="Não visíveis para o cliente." />
            <Controller
              control={control}
              name="marketing_consent"
              render={({ field: { value, onChange } }) => (
                <View style={styles.switchRow}>
                  <Text variant="bodyLarge" style={styles.flex}>
                    Aceita receber comunicações
                  </Text>
                  <Switch value={value} onValueChange={onChange} />
                </View>
              )}
            />
          </ScrollView>
        </Dialog.ScrollArea>
        {duplicateOf || formError ? (
          <View style={styles.footer}>
            {duplicateOf ? (
              <View style={styles.warning}>
                <Text style={styles.warningText}>
                  Este telefone já está registado para {duplicateOf}. Se for outra pessoa (ex.: familiar),
                  confirme para gravar.
                </Text>
                <Button mode="contained" onPress={() => void submit(true)} loading={formState.isSubmitting}>
                  Gravar mesmo assim
                </Button>
              </View>
            ) : null}
            {formError ? <Text style={styles.error}>{formError}</Text> : null}
          </View>
        ) : null}
        <Dialog.Actions>
          <Button onPress={onDismiss}>Cancelar</Button>
          <Button
            mode="contained"
            onPress={() => void submit(false)}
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
  dialog: { maxWidth: 600, width: '94%', alignSelf: 'center', maxHeight: '92%' },
  scrollArea: { paddingHorizontal: 0 },
  form: { gap: spacing.sm, padding: spacing.lg },
  row: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  half: { flexGrow: 1, flexBasis: 220 },
  switchRow: { flexDirection: 'row', alignItems: 'center', gap: spacing.md },
  flex: { flex: 1 },
  footer: { paddingHorizontal: spacing.lg, paddingTop: spacing.md, gap: spacing.sm },
  warning: { backgroundColor: statusColors.warning.background, padding: spacing.md, borderRadius: 8, gap: spacing.sm },
  warningText: { color: statusColors.warning.text },
  error: { color: colors.error },
});
