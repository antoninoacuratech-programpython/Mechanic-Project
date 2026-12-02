import { zodResolver } from '@hookform/resolvers/zod';
import { useEffect, useState } from 'react';
import { Controller, useForm } from 'react-hook-form';
import { StyleSheet, View } from 'react-native';
import { Card, Switch, Text } from 'react-native-paper';

import { Button } from '@/components/Button';
import { z } from 'zod';

import { FormTextField } from '@/components/FormTextField';
import { PageHeader } from '@/components/PageHeader';
import { QueryState } from '@/components/QueryState';
import { Screen } from '@/components/Screen';
import { usePermission } from '@/contexts/AuthContext';
import { useFeedback } from '@/contexts/FeedbackContext';
import { getErrorMessage } from '@/services/api/errors';
import { colors, spacing } from '@/theme/tokens';
import type { Company } from '@/types/api';
import { applyFieldErrors } from '@/utils/formErrors';

import { useCompany, useCompanySubscription, useUpdateCompany } from './queries';
import { SubscriptionCard } from './SubscriptionCard';

const schema = z.object({
  legal_name: z.string().trim().min(1, 'Indique a razão social.'),
  trade_name: z.string().trim().min(1, 'Indique o nome comercial.'),
  email: z.union([z.literal(''), z.string().trim().email('E-mail inválido.')]),
  phone: z.string().trim(),
  default_vat_rate: z
    .string()
    .trim()
    .regex(/^$|^\d{1,3}([.,]\d{1,2})?$/, 'Percentagem inválida (ex.: 14 ou 14,00).'),
  quote_validity_days: z.string().regex(/^\d{1,3}$/, 'Indique um número de dias.'),
  allow_negative_stock: z.boolean(),
});
type FormValues = z.infer<typeof schema>;

function toForm(company: Company): FormValues {
  return {
    legal_name: company.legal_name,
    trade_name: company.trade_name,
    email: company.email,
    phone: company.phone,
    default_vat_rate: company.settings.default_vat_rate ?? '',
    quote_validity_days: String(company.settings.quote_validity_days),
    allow_negative_stock: company.settings.allow_negative_stock,
  };
}

function CompanyForm({ company, canEdit }: { company: Company; canEdit: boolean }) {
  const update = useUpdateCompany();
  const { notify } = useFeedback();
  const [formError, setFormError] = useState<string | null>(null);
  const { control, handleSubmit, reset, setError, formState } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: toForm(company),
  });

  useEffect(() => reset(toForm(company)), [company, reset]);

  const onSubmit = handleSubmit(async (values) => {
    setFormError(null);
    try {
      await update.mutateAsync({
        legal_name: values.legal_name,
        trade_name: values.trade_name,
        email: values.email,
        phone: values.phone,
        settings: {
          default_vat_rate: values.default_vat_rate ? values.default_vat_rate.replace(',', '.') : null,
          quote_validity_days: Number(values.quote_validity_days),
          allow_negative_stock: values.allow_negative_stock,
        },
      });
      notify('Dados da empresa guardados.');
    } catch (error) {
      const mapped = applyFieldErrors(error, setError, {
        default_vat_rate: 'default_vat_rate',
        quote_validity_days: 'quote_validity_days',
      });
      if (!mapped) setFormError(getErrorMessage(error));
    }
  });

  return (
    <Card mode="outlined">
      <Card.Title title="Dados e configurações" subtitle={`NIF ${company.nif} · ${company.status_label}`} />
      <Card.Content style={styles.form}>
        <View style={styles.row}>
          <View style={styles.half}>
            <FormTextField control={control} name="legal_name" label="Razão social" disabled={!canEdit} />
          </View>
          <View style={styles.half}>
            <FormTextField control={control} name="trade_name" label="Nome comercial" disabled={!canEdit} />
          </View>
        </View>
        <View style={styles.row}>
          <View style={styles.half}>
            <FormTextField
              control={control}
              name="email"
              label="E-mail"
              keyboardType="email-address"
              autoCapitalize="none"
              disabled={!canEdit}
            />
          </View>
          <View style={styles.half}>
            <FormTextField control={control} name="phone" label="Telefone" keyboardType="phone-pad" disabled={!canEdit} />
          </View>
        </View>
        <View style={styles.row}>
          <View style={styles.half}>
            <FormTextField
              control={control}
              name="default_vat_rate"
              label="Taxa de IVA por omissão (%)"
              keyboardType="decimal-pad"
              hint="Obrigatória antes de emitir orçamentos (Fase 3)."
              disabled={!canEdit}
            />
          </View>
          <View style={styles.half}>
            <FormTextField
              control={control}
              name="quote_validity_days"
              label="Validade dos orçamentos (dias)"
              keyboardType="number-pad"
              disabled={!canEdit}
            />
          </View>
        </View>
        <Controller
          control={control}
          name="allow_negative_stock"
          render={({ field: { value, onChange } }) => (
            <View style={styles.switchRow}>
              <Text variant="bodyLarge" style={styles.flex}>
                Permitir stock negativo
              </Text>
              <Switch value={value} onValueChange={onChange} disabled={!canEdit} />
            </View>
          )}
        />
        <Text variant="bodySmall" style={styles.muted}>
          Moeda: {company.settings.currency} · Fuso horário: {company.settings.timezone}. O NIF e o
          plano são geridos pelo suporte SysMach.
        </Text>
        {formError ? <Text style={styles.error}>{formError}</Text> : null}
        {canEdit ? (
          <Button
            mode="contained"
            style={styles.save}
            onPress={() => void onSubmit()}
            loading={formState.isSubmitting}
            disabled={formState.isSubmitting || !formState.isDirty}
          >
            Guardar alterações
          </Button>
        ) : null}
      </Card.Content>
    </Card>
  );
}

export function CompanyScreen() {
  const canEdit = usePermission('tenant.change');
  const canSeeSubscription = usePermission('subscription.view');
  const company = useCompany();
  const subscription = useCompanySubscription(canSeeSubscription);

  return (
    <Screen>
      <PageHeader title="Empresa" subtitle="Dados da empresa, configurações e assinatura." />
      <QueryState query={company} loadingMessage="A carregar a empresa…">
        {(data) => <CompanyForm company={data} canEdit={canEdit} />}
      </QueryState>
      {canSeeSubscription ? (
        <QueryState query={subscription} loadingMessage="A carregar a assinatura…">
          {(data) => <SubscriptionCard subscription={data} />}
        </QueryState>
      ) : null}
    </Screen>
  );
}

const styles = StyleSheet.create({
  form: { gap: spacing.sm },
  row: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  half: { flexGrow: 1, flexBasis: 260 },
  switchRow: { flexDirection: 'row', alignItems: 'center', gap: spacing.md, paddingVertical: spacing.sm },
  flex: { flex: 1 },
  muted: { color: colors.textMuted },
  error: { color: colors.error },
  save: { alignSelf: 'flex-start' },
});
