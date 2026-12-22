import { zodResolver } from '@hookform/resolvers/zod';
import { useEffect, useState } from 'react';
import { Controller, useForm } from 'react-hook-form';
import { StyleSheet, View } from 'react-native';
import { Switch, Text } from 'react-native-paper';

import { z } from 'zod';

import { Button } from '@/components/Button';
import { FormTextField } from '@/components/FormTextField';
import { PageHeader } from '@/components/PageHeader';
import { QueryState } from '@/components/QueryState';
import { SectionCard } from '@/components/SectionCard';
import { Screen } from '@/components/Screen';
import { usePermission } from '@/contexts/AuthContext';
import { useFeedback } from '@/contexts/FeedbackContext';
import { getErrorMessage } from '@/services/api/errors';
import { colors, spacing } from '@/theme/tokens';
import type { Oficina } from '@/types/api';
import { applyFieldErrors } from '@/utils/formErrors';

import { useOficina, useUpdateOficina } from './queries';

const schema = z.object({
  name: z.string().trim().min(1, 'Indique o nome da oficina.'),
  legal_name: z.string().trim(),
  nif: z.string().trim(),
  email: z.union([z.literal(''), z.string().trim().email('E-mail inválido.')]),
  phone: z.string().trim(),
  address: z.string().trim(),
  city: z.string().trim(),
  province: z.string().trim(),
  default_vat_rate: z
    .string()
    .trim()
    .regex(/^$|^\d{1,3}([.,]\d{1,2})?$/, 'Percentagem inválida (ex.: 14 ou 14,00).'),
  quote_validity_days: z.string().regex(/^\d{1,3}$/, 'Indique um número de dias.'),
  allow_negative_stock: z.boolean(),
});
type FormValues = z.infer<typeof schema>;

function toForm(oficina: Oficina): FormValues {
  return {
    name: oficina.name,
    legal_name: oficina.legal_name,
    nif: oficina.nif,
    email: oficina.email,
    phone: oficina.phone,
    address: oficina.address,
    city: oficina.city,
    province: oficina.province,
    default_vat_rate: oficina.default_vat_rate ?? '',
    quote_validity_days: String(oficina.quote_validity_days),
    allow_negative_stock: oficina.allow_negative_stock,
  };
}

function OficinaForm({ oficina, canEdit }: { oficina: Oficina; canEdit: boolean }) {
  const update = useUpdateOficina();
  const { notify } = useFeedback();
  const [formError, setFormError] = useState<string | null>(null);
  const { control, handleSubmit, reset, setError, formState } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: toForm(oficina),
  });

  useEffect(() => reset(toForm(oficina)), [oficina, reset]);

  const onSubmit = handleSubmit(async (values) => {
    setFormError(null);
    try {
      await update.mutateAsync({
        ...values,
        default_vat_rate: values.default_vat_rate ? values.default_vat_rate.replace(',', '.') : null,
        quote_validity_days: Number(values.quote_validity_days),
      });
      notify('Dados da oficina guardados.');
    } catch (error) {
      if (!applyFieldErrors(error, setError)) setFormError(getErrorMessage(error));
    }
  });

  const field = (name: keyof FormValues, label: string, extra: object = {}) => (
    <View style={styles.half}>
      <FormTextField control={control} name={name} label={label} disabled={!canEdit} {...extra} />
    </View>
  );

  return (
    <SectionCard title="Identificação e regras" icon="warehouse">
      <View style={styles.form}>
        <View style={styles.row}>
          {field('name', 'Nome da oficina')}
          {field('legal_name', 'Razão social')}
        </View>
        <View style={styles.row}>
          {field('nif', 'NIF')}
          {field('phone', 'Telefone', { keyboardType: 'phone-pad' })}
          {field('email', 'E-mail', { keyboardType: 'email-address', autoCapitalize: 'none' })}
        </View>
        <View style={styles.row}>
          {field('address', 'Morada')}
          {field('city', 'Cidade')}
          {field('province', 'Província')}
        </View>
        <View style={styles.row}>
          {field('default_vat_rate', 'Taxa de IVA por omissão (%)', { keyboardType: 'decimal-pad' })}
          {field('quote_validity_days', 'Validade dos orçamentos (dias)', { keyboardType: 'number-pad' })}
        </View>
        <Controller
          control={control}
          name="allow_negative_stock"
          render={({ field: { value, onChange } }) => (
            <View style={styles.switchRow}>
              <Text variant="bodyLarge" style={styles.flex}>
                Permitir estoque negativo
              </Text>
              <Switch value={value} onValueChange={onChange} disabled={!canEdit} />
            </View>
          )}
        />
        <Text variant="bodySmall" style={styles.muted}>
          Moeda: {oficina.currency} (Kz) · Fuso horário: {oficina.timezone}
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
      </View>
    </SectionCard>
  );
}

/** Dados da oficina: identificação, contactos e regras de orçamento/estoque. */
export function CompanyScreen() {
  const canEdit = usePermission('oficina.change');
  const oficina = useOficina();
  return (
    <Screen>
      <PageHeader title="Dados da oficina" subtitle="Aparecem nos orçamentos e ordens de serviço." />
      <QueryState query={oficina} loadingMessage="A carregar a oficina…">
        {(data) => <OficinaForm oficina={data} canEdit={canEdit} />}
      </QueryState>
    </Screen>
  );
}

const styles = StyleSheet.create({
  form: { gap: spacing.lg },
  row: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.lg },
  half: { flexGrow: 1, flexBasis: 220 },
  switchRow: { flexDirection: 'row', alignItems: 'center', gap: spacing.md, paddingVertical: spacing.sm },
  flex: { flex: 1 },
  muted: { color: colors.textMuted },
  error: { color: colors.error },
  save: { alignSelf: 'flex-start' },
});
