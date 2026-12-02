import { zodResolver } from '@hookform/resolvers/zod';
import { useEffect, useState } from 'react';
import { Controller, useForm } from 'react-hook-form';
import { ScrollView, StyleSheet } from 'react-native';
import { Dialog, Portal, Text } from 'react-native-paper';

import { Button } from '@/components/Button';
import { z } from 'zod';

import { DevLinkNotice } from '@/components/DevLinkNotice';
import { FormTextField } from '@/components/FormTextField';
import { RoleRadioGroup } from '@/components/RoleRadioGroup';
import { useFeedback } from '@/contexts/FeedbackContext';
import { getErrorMessage } from '@/services/api/errors';
import { colors, spacing } from '@/theme/tokens';
import type { StaffRole } from '@/types/api';
import { applyFieldErrors } from '@/utils/formErrors';

import { useCreateInvitation } from './queries';

const schema = z.object({
  email: z.string().trim().min(1, 'Indique o e-mail.').email('E-mail inválido.'),
  role: z.custom<StaffRole>(),
});
type FormValues = z.infer<typeof schema>;

export function InviteDialog({ visible, onDismiss }: { visible: boolean; onDismiss: () => void }) {
  const create = useCreateInvitation();
  const { notify } = useFeedback();
  const [devLink, setDevLink] = useState<string | null>(null);
  const [formError, setFormError] = useState<string | null>(null);
  const { control, handleSubmit, reset, setError, formState } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { email: '', role: 'MECHANIC' },
  });

  useEffect(() => {
    if (visible) {
      reset({ email: '', role: 'MECHANIC' });
      setDevLink(null);
      setFormError(null);
    }
  }, [visible, reset]);

  const onSubmit = handleSubmit(async (values) => {
    setFormError(null);
    try {
      const invitation = await create.mutateAsync(values);
      notify(`Convite enviado para ${invitation.email}.`);
      if (invitation.dev_invite_link) setDevLink(invitation.dev_invite_link);
      else onDismiss();
    } catch (error) {
      if (!applyFieldErrors(error, setError)) setFormError(getErrorMessage(error));
    }
  });

  return (
    <Portal>
      <Dialog visible={visible} onDismiss={onDismiss} style={styles.dialog}>
        <Dialog.Title>Convidar para a equipa</Dialog.Title>
        <Dialog.ScrollArea style={styles.scrollArea}>
          <ScrollView contentContainerStyle={styles.form}>
            {devLink ? (
              <DevLinkNotice link={devLink} />
            ) : (
              <>
                <FormTextField
                  control={control}
                  name="email"
                  label="E-mail"
                  keyboardType="email-address"
                  autoCapitalize="none"
                />
                <Text variant="labelLarge">Perfil</Text>
                <Controller
                  control={control}
                  name="role"
                  render={({ field }) => <RoleRadioGroup value={field.value} onChange={field.onChange} />}
                />
                <Text variant="bodySmall" style={styles.muted}>
                  O convite é válido durante 72 horas. Só pode atribuir perfis abaixo do seu.
                </Text>
                {formError ? <Text style={styles.error}>{formError}</Text> : null}
              </>
            )}
          </ScrollView>
        </Dialog.ScrollArea>
        <Dialog.Actions>
          <Button onPress={onDismiss}>{devLink ? 'Fechar' : 'Cancelar'}</Button>
          {devLink ? null : (
            <Button
              mode="contained"
              onPress={() => void onSubmit()}
              loading={formState.isSubmitting}
              disabled={formState.isSubmitting}
            >
              Enviar convite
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
  muted: { color: colors.textMuted },
  error: { color: colors.error },
});
