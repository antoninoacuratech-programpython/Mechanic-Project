import { zodResolver } from '@hookform/resolvers/zod';
import { useEffect, useState } from 'react';
import { Controller, useForm } from 'react-hook-form';
import { ScrollView, StyleSheet } from 'react-native';
import { Dialog, Portal, RadioButton, Text } from 'react-native-paper';

import { Button } from '@/components/Button';
import { z } from 'zod';

import { FormTextField } from '@/components/FormTextField';
import { useFeedback } from '@/contexts/FeedbackContext';
import { getErrorMessage } from '@/services/api/errors';
import { colors, spacing } from '@/theme/tokens';
import { formatKz } from '@/utils/format';
import { applyFieldErrors } from '@/utils/formErrors';

import { useOnboardTenant, usePlans } from './queries';

const schema = z.object({
  legal_name: z.string().trim().min(1, 'Indique a razão social.'),
  trade_name: z.string().trim().min(1, 'Indique o nome comercial.'),
  nif: z.string().trim().min(1, 'Indique o NIF.'),
  email: z.union([z.literal(''), z.string().trim().email('E-mail inválido.')]),
  phone: z.string().trim(),
  plan: z.string().min(1, 'Escolha um plano.'),
});
type FormValues = z.infer<typeof schema>;
const EMPTY: FormValues = { legal_name: '', trade_name: '', nif: '', email: '', phone: '', plan: '' };

export function OnboardTenantDialog({ visible, onDismiss }: { visible: boolean; onDismiss: () => void }) {
  const plans = usePlans();
  const onboard = useOnboardTenant();
  const { notify } = useFeedback();
  const [formError, setFormError] = useState<string | null>(null);
  const { control, handleSubmit, reset, setError, formState } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: EMPTY,
  });

  useEffect(() => {
    if (visible) {
      reset(EMPTY);
      setFormError(null);
    }
  }, [visible, reset]);

  const activePlans = plans.data?.results.filter((plan) => plan.is_active) ?? [];

  const onSubmit = handleSubmit(async (values) => {
    setFormError(null);
    try {
      const tenant = await onboard.mutateAsync(values);
      notify(`${tenant.trade_name} registada. Convide agora o Proprietário.`);
      onDismiss();
    } catch (error) {
      if (!applyFieldErrors(error, setError)) setFormError(getErrorMessage(error));
    }
  });

  return (
    <Portal>
      <Dialog visible={visible} onDismiss={onDismiss} style={styles.dialog}>
        <Dialog.Title>Registar empresa</Dialog.Title>
        <Dialog.ScrollArea style={styles.scrollArea}>
          <ScrollView contentContainerStyle={styles.form} keyboardShouldPersistTaps="handled">
            <FormTextField control={control} name="legal_name" label="Razão social" />
            <FormTextField control={control} name="trade_name" label="Nome comercial" />
            <FormTextField control={control} name="nif" label="NIF" autoCapitalize="characters" />
            <FormTextField control={control} name="email" label="E-mail" keyboardType="email-address" autoCapitalize="none" />
            <FormTextField control={control} name="phone" label="Telefone" keyboardType="phone-pad" />
            <Text variant="labelLarge">Plano</Text>
            {activePlans.length === 0 ? (
              <Text style={styles.error}>Não há planos activos. Crie um plano em "Planos" primeiro.</Text>
            ) : (
              <Controller
                control={control}
                name="plan"
                render={({ field, fieldState }) => (
                  <>
                    <RadioButton.Group value={field.value} onValueChange={field.onChange}>
                      {activePlans.map((plan) => (
                        <RadioButton.Item
                          key={plan.id}
                          value={plan.code}
                          label={`${plan.name} — ${formatKz(plan.monthly_price)}/mês${plan.trial_days ? ` · ${plan.trial_days} dias de teste` : ''}`}
                          position="leading"
                          labelStyle={styles.left}
                        />
                      ))}
                    </RadioButton.Group>
                    {fieldState.error ? <Text style={styles.error}>{fieldState.error.message}</Text> : null}
                  </>
                )}
              />
            )}
            {formError ? <Text style={styles.error}>{formError}</Text> : null}
          </ScrollView>
        </Dialog.ScrollArea>
        <Dialog.Actions>
          <Button onPress={onDismiss}>Cancelar</Button>
          <Button
            mode="contained"
            onPress={() => void onSubmit()}
            loading={formState.isSubmitting}
            disabled={formState.isSubmitting || activePlans.length === 0}
          >
            Registar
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
  left: { textAlign: 'left' },
  error: { color: colors.error },
});
