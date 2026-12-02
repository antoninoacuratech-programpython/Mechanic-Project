import { zodResolver } from '@hookform/resolvers/zod';
import { useQuery } from '@tanstack/react-query';
import { Link, useLocalSearchParams, useRouter } from 'expo-router';
import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { StyleSheet } from 'react-native';
import { Text } from 'react-native-paper';

import { Button } from '@/components/Button';

import { FormTextField } from '@/components/FormTextField';
import { QueryState } from '@/components/QueryState';
import { useAuth } from '@/contexts/AuthContext';
import { acceptInvitation, previewInvitation } from '@/services/api/auth';
import { getErrorMessage } from '@/services/api/errors';
import { colors } from '@/theme/tokens';
import type { InvitationPreview } from '@/types/api';
import { applyFieldErrors } from '@/utils/formErrors';

import { AuthLayout } from './AuthLayout';
import {
  type AcceptExistingAccountForm,
  acceptExistingAccountSchema,
  type AcceptNewAccountForm,
  acceptNewAccountSchema,
} from './schemas';

function useAccept(token: string) {
  const { applyTokens } = useAuth();
  const router = useRouter();
  return async (input: { password: string; first_name?: string; last_name?: string }) => {
    await applyTokens(await acceptInvitation({ token, ...input }));
    router.replace('/');
  };
}

function NewAccountForm({ token }: { token: string }) {
  const accept = useAccept(token);
  const [formError, setFormError] = useState<string | null>(null);
  const { control, handleSubmit, setError, formState } = useForm<AcceptNewAccountForm>({
    resolver: zodResolver(acceptNewAccountSchema),
    defaultValues: { first_name: '', last_name: '', new_password: '', confirm_password: '' },
  });
  const onSubmit = handleSubmit(async (values) => {
    setFormError(null);
    try {
      await accept({
        password: values.new_password,
        first_name: values.first_name,
        last_name: values.last_name,
      });
    } catch (error) {
      if (!applyFieldErrors(error, setError)) setFormError(getErrorMessage(error));
    }
  });
  return (
    <>
      <FormTextField control={control} name="first_name" label="Nome" autoComplete="given-name" />
      <FormTextField control={control} name="last_name" label="Apelido" autoComplete="family-name" />
      <FormTextField control={control} name="new_password" label="Palavra-passe" secureTextEntry />
      <FormTextField
        control={control}
        name="confirm_password"
        label="Confirmar palavra-passe"
        secureTextEntry
      />
      {formError ? <Text style={styles.error}>{formError}</Text> : null}
      <Button
        mode="contained"
        onPress={() => void onSubmit()}
        loading={formState.isSubmitting}
        disabled={formState.isSubmitting}
      >
        Criar conta e entrar
      </Button>
    </>
  );
}

function ExistingAccountForm({ token }: { token: string }) {
  const accept = useAccept(token);
  const [formError, setFormError] = useState<string | null>(null);
  const { control, handleSubmit, formState } = useForm<AcceptExistingAccountForm>({
    resolver: zodResolver(acceptExistingAccountSchema),
    defaultValues: { password: '' },
  });
  const onSubmit = handleSubmit(async ({ password }) => {
    setFormError(null);
    try {
      await accept({ password });
    } catch (error) {
      setFormError(getErrorMessage(error));
    }
  });
  return (
    <>
      <Text variant="bodyMedium">Já tem conta SysMach: confirme a sua palavra-passe.</Text>
      <FormTextField control={control} name="password" label="Palavra-passe" secureTextEntry />
      {formError ? <Text style={styles.error}>{formError}</Text> : null}
      <Button
        mode="contained"
        onPress={() => void onSubmit()}
        loading={formState.isSubmitting}
        disabled={formState.isSubmitting}
      >
        Aceitar convite
      </Button>
    </>
  );
}

export function AcceptInviteScreen() {
  const { token = '' } = useLocalSearchParams<{ token?: string }>();
  const preview = useQuery({
    queryKey: ['invitation-preview', token],
    queryFn: () => previewInvitation(token),
    enabled: Boolean(token),
    retry: false,
  });

  return (
    <AuthLayout title="Convite para a equipa">
      {!token ? (
        <Text>Endereço de convite incompleto.</Text>
      ) : (
        <QueryState query={preview} loadingMessage="A validar o convite…">
          {(invite: InvitationPreview) => (
            <>
              <Text variant="bodyLarge">
                Foi convidado para <Text style={styles.bold}>{invite.company}</Text> como{' '}
                <Text style={styles.bold}>{invite.role_label}</Text> ({invite.email}).
              </Text>
              {invite.has_account ? (
                <ExistingAccountForm token={token} />
              ) : (
                <NewAccountForm token={token} />
              )}
            </>
          )}
        </QueryState>
      )}
      <Link href="/login" style={styles.link}>
        Ir para o início de sessão
      </Link>
    </AuthLayout>
  );
}

const styles = StyleSheet.create({
  error: { color: colors.error },
  bold: { fontWeight: '700' },
  link: { color: colors.orange700, textAlign: 'center', fontWeight: '600' },
});
