/** Diálogos das acções sobre uma empresa na consola da plataforma. */
import { useEffect, useState } from 'react';
import { ScrollView, StyleSheet } from 'react-native';
import { Dialog, Portal, RadioButton, Text, TextInput } from 'react-native-paper';

import { Button } from '@/components/Button';

import { DevLinkNotice } from '@/components/DevLinkNotice';
import { useFeedback } from '@/contexts/FeedbackContext';
import { getErrorMessage } from '@/services/api/errors';
import { colors, spacing } from '@/theme/tokens';
import type { PlatformTenant } from '@/types/api';
import { formatKz } from '@/utils/format';

import { useInviteOwner, usePlans, useTenantAction } from './queries';

export type TenantDialog = 'invite-owner' | 'activate' | 'change-plan' | null;

interface Props {
  tenant: PlatformTenant | null;
  dialog: TenantDialog;
  onDismiss: () => void;
}

export function TenantActionDialogs({ tenant, dialog, onDismiss }: Props) {
  const { notify } = useFeedback();
  const action = useTenantAction();
  const invite = useInviteOwner();
  const plans = usePlans();
  const [email, setEmail] = useState('');
  const [months, setMonths] = useState('1');
  const [planCode, setPlanCode] = useState('');
  const [devLink, setDevLink] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setEmail(tenant?.email ?? '');
    setMonths('1');
    setPlanCode(tenant?.subscription?.plan.code ?? '');
    setDevLink(null);
    setError(null);
  }, [tenant, dialog]);

  if (!tenant || !dialog) return null;
  const busy = action.isPending || invite.isPending;

  const submit = async () => {
    setError(null);
    try {
      if (dialog === 'invite-owner') {
        const created = await invite.mutateAsync({ id: tenant.id, email });
        notify(`Convite de Proprietário enviado para ${created.email}.`);
        if (created.dev_invite_link) {
          setDevLink(created.dev_invite_link);
          return;
        }
      } else if (dialog === 'activate') {
        await action.mutateAsync({ id: tenant.id, action: 'activate', body: { months: Number(months) } });
        notify('Pagamento registado: assinatura activa.');
      } else {
        await action.mutateAsync({ id: tenant.id, action: 'change-plan', body: { plan: planCode } });
        notify('Plano alterado.');
      }
      onDismiss();
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  const titles = {
    'invite-owner': 'Convidar Proprietário',
    activate: 'Registar pagamento',
    'change-plan': 'Mudar de plano',
  } as const;

  return (
    <Portal>
      <Dialog visible onDismiss={onDismiss} style={styles.dialog}>
        <Dialog.Title>{titles[dialog]}</Dialog.Title>
        <Dialog.ScrollArea style={styles.scrollArea}>
          <ScrollView contentContainerStyle={styles.form}>
            <Text style={styles.muted}>{tenant.trade_name}</Text>
            {devLink ? (
              <DevLinkNotice link={devLink} />
            ) : dialog === 'invite-owner' ? (
              <TextInput
                mode="outlined"
                label="E-mail do Proprietário"
                value={email}
                onChangeText={setEmail}
                keyboardType="email-address"
                autoCapitalize="none"
              />
            ) : dialog === 'activate' ? (
              <TextInput
                mode="outlined"
                label="Meses pagos"
                value={months}
                onChangeText={(value) => setMonths(value.replace(/\D/g, ''))}
                keyboardType="number-pad"
              />
            ) : (
              <RadioButton.Group value={planCode} onValueChange={setPlanCode}>
                {(plans.data?.results ?? [])
                  .filter((plan) => plan.is_active)
                  .map((plan) => (
                    <RadioButton.Item
                      key={plan.id}
                      value={plan.code}
                      label={`${plan.name} — ${formatKz(plan.monthly_price)}/mês`}
                      position="leading"
                      labelStyle={styles.left}
                    />
                  ))}
              </RadioButton.Group>
            )}
            {error ? <Text style={styles.error}>{error}</Text> : null}
          </ScrollView>
        </Dialog.ScrollArea>
        <Dialog.Actions>
          <Button onPress={onDismiss}>{devLink ? 'Fechar' : 'Cancelar'}</Button>
          {devLink ? null : (
            <Button mode="contained" onPress={() => void submit()} loading={busy} disabled={busy}>
              Confirmar
            </Button>
          )}
        </Dialog.Actions>
      </Dialog>
    </Portal>
  );
}

const styles = StyleSheet.create({
  dialog: { maxWidth: 520, width: '92%', alignSelf: 'center', maxHeight: '90%' },
  scrollArea: { paddingHorizontal: 0 },
  form: { gap: spacing.sm, padding: spacing.lg },
  left: { textAlign: 'left' },
  muted: { color: colors.textMuted },
  error: { color: colors.error },
});
