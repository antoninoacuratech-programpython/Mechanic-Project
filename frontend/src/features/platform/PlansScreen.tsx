import { zodResolver } from '@hookform/resolvers/zod';
import { useEffect, useState } from 'react';
import { Controller, useForm } from 'react-hook-form';
import { ScrollView, StyleSheet, View } from 'react-native';
import { Card, Dialog, IconButton, Portal, Switch, Text } from 'react-native-paper';

import { Button } from '@/components/Button';
import { z } from 'zod';

import { EmptyState } from '@/components/EmptyState';
import { FormTextField } from '@/components/FormTextField';
import { PageHeader } from '@/components/PageHeader';
import { QueryState } from '@/components/QueryState';
import { Screen } from '@/components/Screen';
import { StatusChip } from '@/components/StatusChip';
import { useFeedback } from '@/contexts/FeedbackContext';
import { getErrorMessage } from '@/services/api/errors';
import { colors, spacing } from '@/theme/tokens';
import type { Plan } from '@/types/api';
import { formatKz } from '@/utils/format';
import { applyFieldErrors } from '@/utils/formErrors';

import { usePlans, useSavePlan } from './queries';

// Limites: vazio = ilimitado.
const limit = z.string().regex(/^\d*$/, 'Apenas algarismos (vazio = ilimitado).');
const schema = z.object({
  code: z.string().trim().regex(/^[a-z0-9-]{2,40}$/, 'Minúsculas, algarismos e hífen (ex.: basico).'),
  name: z.string().trim().min(1, 'Indique o nome.'),
  monthly_price: z.string().trim().regex(/^\d+([.,]\d{1,2})?$/, 'Valor inválido (ex.: 15000).'),
  trial_days: z.string().regex(/^\d{1,3}$/, 'Indique os dias (0 = sem teste).'),
  max_workshops: limit,
  max_users: limit,
  max_orders_month: limit,
  max_storage_mb: limit,
  is_active: z.boolean(),
});
type FormValues = z.infer<typeof schema>;

const EMPTY: FormValues = {
  code: '',
  name: '',
  monthly_price: '',
  trial_days: '14',
  max_workshops: '',
  max_users: '',
  max_orders_month: '',
  max_storage_mb: '',
  is_active: true,
};

const asLimit = (value: string) => (value === '' ? null : Number(value));
const fromLimit = (value: number | null) => (value === null ? '' : String(value));

function PlanDialog({ plan, visible, onDismiss }: { plan: Plan | null; visible: boolean; onDismiss: () => void }) {
  const save = useSavePlan();
  const { notify } = useFeedback();
  const [formError, setFormError] = useState<string | null>(null);
  const { control, handleSubmit, reset, setError, formState } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: EMPTY,
  });

  useEffect(() => {
    if (!visible) return;
    setFormError(null);
    reset(
      plan
        ? {
            code: plan.code,
            name: plan.name,
            monthly_price: plan.monthly_price,
            trial_days: String(plan.trial_days),
            max_workshops: fromLimit(plan.max_workshops),
            max_users: fromLimit(plan.max_users),
            max_orders_month: fromLimit(plan.max_orders_month),
            max_storage_mb: fromLimit(plan.max_storage_mb),
            is_active: plan.is_active,
          }
        : EMPTY,
    );
  }, [visible, plan, reset]);

  const onSubmit = handleSubmit(async (values) => {
    setFormError(null);
    try {
      await save.mutateAsync({
        id: plan?.id,
        input: {
          code: values.code,
          name: values.name,
          monthly_price: values.monthly_price.replace(',', '.'),
          trial_days: Number(values.trial_days),
          max_workshops: asLimit(values.max_workshops),
          max_users: asLimit(values.max_users),
          max_orders_month: asLimit(values.max_orders_month),
          max_storage_mb: asLimit(values.max_storage_mb),
          is_active: values.is_active,
        },
      });
      notify(plan ? 'Plano actualizado.' : 'Plano criado.');
      onDismiss();
    } catch (error) {
      if (!applyFieldErrors(error, setError)) setFormError(getErrorMessage(error));
    }
  });

  return (
    <Portal>
      <Dialog visible={visible} onDismiss={onDismiss} style={styles.dialog}>
        <Dialog.Title>{plan ? 'Editar plano' : 'Novo plano'}</Dialog.Title>
        <Dialog.ScrollArea style={styles.scrollArea}>
          <ScrollView contentContainerStyle={styles.form} keyboardShouldPersistTaps="handled">
            <FormTextField
              control={control}
              name="code"
              label="Código"
              autoCapitalize="none"
              disabled={Boolean(plan)}
              hint={plan ? 'O código não pode ser alterado.' : undefined}
            />
            <FormTextField control={control} name="name" label="Nome" />
            <View style={styles.row}>
              <View style={styles.half}>
                <FormTextField control={control} name="monthly_price" label="Preço mensal (Kz)" keyboardType="decimal-pad" />
              </View>
              <View style={styles.half}>
                <FormTextField control={control} name="trial_days" label="Dias de teste" keyboardType="number-pad" />
              </View>
            </View>
            <Text variant="labelLarge">Limites (vazio = ilimitado)</Text>
            <View style={styles.row}>
              <View style={styles.half}>
                <FormTextField control={control} name="max_workshops" label="Oficinas" keyboardType="number-pad" />
              </View>
              <View style={styles.half}>
                <FormTextField control={control} name="max_users" label="Utilizadores" keyboardType="number-pad" />
              </View>
              <View style={styles.half}>
                <FormTextField control={control} name="max_orders_month" label="OS por mês" keyboardType="number-pad" />
              </View>
              <View style={styles.half}>
                <FormTextField control={control} name="max_storage_mb" label="Armazenamento (MB)" keyboardType="number-pad" />
              </View>
            </View>
            <Controller
              control={control}
              name="is_active"
              render={({ field: { value, onChange } }) => (
                <View style={styles.switchRow}>
                  <Text variant="bodyLarge" style={styles.flex}>
                    Disponível para novas assinaturas
                  </Text>
                  <Switch value={value} onValueChange={onChange} />
                </View>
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

function limitText(label: string, value: number | null): string {
  return `${label}: ${value === null ? 'ilimitado' : value}`;
}

export function PlansScreen() {
  const plans = usePlans();
  const [editing, setEditing] = useState<Plan | null>(null);
  const [open, setOpen] = useState(false);

  const openDialog = (plan: Plan | null) => {
    setEditing(plan);
    setOpen(true);
  };

  return (
    <Screen>
      <PageHeader
        title="Planos"
        subtitle="Planos comerciais e limites de utilização."
        actions={
          <Button mode="contained" icon="plus" onPress={() => openDialog(null)}>
            Novo plano
          </Button>
        }
      />
      <QueryState query={plans} loadingMessage="A carregar planos…">
        {(page) =>
          page.results.length === 0 ? (
            <EmptyState icon="tag-outline" title="Ainda não há planos" description="Crie o primeiro plano para registar empresas." />
          ) : (
            <View style={styles.list}>
              {page.results.map((plan) => (
                <Card key={plan.id} mode="outlined">
                  <Card.Content style={styles.cardRow}>
                    <View style={styles.texts}>
                      <Text variant="titleMedium">
                        {plan.name} <Text style={styles.muted}>({plan.code})</Text>
                      </Text>
                      <Text variant="bodyLarge" style={styles.price}>
                        {formatKz(plan.monthly_price)} / mês
                      </Text>
                      <Text style={styles.muted}>
                        {[
                          limitText('Oficinas', plan.max_workshops),
                          limitText('Utilizadores', plan.max_users),
                          limitText('OS/mês', plan.max_orders_month),
                          `${plan.trial_days} dias de teste`,
                        ].join(' · ')}
                      </Text>
                      <StatusChip label={plan.is_active ? 'Disponível' : 'Indisponível'} tone={plan.is_active ? 'success' : 'danger'} />
                    </View>
                    <IconButton icon="pencil-outline" accessibilityLabel={`Editar ${plan.name}`} onPress={() => openDialog(plan)} />
                  </Card.Content>
                </Card>
              ))}
            </View>
          )
        }
      </QueryState>
      <PlanDialog plan={editing} visible={open} onDismiss={() => setOpen(false)} />
    </Screen>
  );
}

const styles = StyleSheet.create({
  dialog: { maxWidth: 560, width: '92%', alignSelf: 'center', maxHeight: '90%' },
  scrollArea: { paddingHorizontal: 0 },
  form: { gap: spacing.sm, padding: spacing.lg },
  row: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  half: { flexGrow: 1, flexBasis: 200 },
  switchRow: { flexDirection: 'row', alignItems: 'center', gap: spacing.md },
  flex: { flex: 1 },
  error: { color: colors.error },
  list: { gap: spacing.md },
  cardRow: { flexDirection: 'row', alignItems: 'flex-start', gap: spacing.md },
  texts: { flex: 1, gap: spacing.xs },
  muted: { color: colors.textMuted },
  price: { color: colors.orange700, fontWeight: '700' },
});
