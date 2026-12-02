import { zodResolver } from '@hookform/resolvers/zod';
import { useRouter } from 'expo-router';
import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { StyleSheet } from 'react-native';
import { Card, List, Text } from 'react-native-paper';

import { Button } from '@/components/Button';

import { FormTextField } from '@/components/FormTextField';
import { PageHeader } from '@/components/PageHeader';
import { Screen } from '@/components/Screen';
import { useAuth } from '@/contexts/AuthContext';
import { useFeedback } from '@/contexts/FeedbackContext';
import { type ChangePasswordForm, changePasswordSchema } from '@/features/auth/schemas';
import { changePassword } from '@/services/api/auth';
import { getErrorMessage } from '@/services/api/errors';
import { colors, spacing } from '@/theme/tokens';
import { applyFieldErrors } from '@/utils/formErrors';

export function AccountScreen() {
  const { session, endLocally, logout } = useAuth();
  const { notify } = useFeedback();
  const router = useRouter();
  const [formError, setFormError] = useState<string | null>(null);
  const { control, handleSubmit, setError, formState } = useForm<ChangePasswordForm>({
    resolver: zodResolver(changePasswordSchema),
    defaultValues: { current_password: '', new_password: '', confirm_password: '' },
  });

  const onSubmit = handleSubmit(async (values) => {
    setFormError(null);
    try {
      await changePassword(values.current_password, values.new_password);
      // O backend termina todas as sessões, incluindo esta.
      notify('Palavra-passe alterada. Inicie sessão com a nova palavra-passe.');
      await endLocally();
      router.replace('/login');
    } catch (error) {
      if (!applyFieldErrors(error, setError)) setFormError(getErrorMessage(error));
    }
  });

  const user = session!.user;
  const membership = session!.active_membership;

  return (
    <Screen>
      <PageHeader title="A minha conta" />
      <Card mode="outlined">
        <List.Item title={user.full_name} description={user.email} left={(p) => <List.Icon {...p} icon="account" />} />
        {membership ? (
          <List.Item
            title={membership.tenant.trade_name}
            description={membership.role_label}
            left={(p) => <List.Icon {...p} icon="office-building-outline" />}
          />
        ) : null}
        {session!.memberships.length > 1 ? (
          <Card.Actions>
            <Button onPress={() => router.navigate('/select-tenant')}>Mudar de empresa</Button>
          </Card.Actions>
        ) : null}
      </Card>
      <Card mode="outlined">
        <Card.Title title="Alterar palavra-passe" subtitle="Todas as sessões abertas serão terminadas." />
        <Card.Content style={styles.form}>
          <FormTextField control={control} name="current_password" label="Palavra-passe actual" secureTextEntry />
          <FormTextField control={control} name="new_password" label="Nova palavra-passe" secureTextEntry />
          <FormTextField control={control} name="confirm_password" label="Confirmar nova palavra-passe" secureTextEntry />
          {formError ? <Text style={styles.error}>{formError}</Text> : null}
          <Button
            mode="contained"
            style={styles.button}
            onPress={() => void onSubmit()}
            loading={formState.isSubmitting}
            disabled={formState.isSubmitting}
          >
            Alterar palavra-passe
          </Button>
        </Card.Content>
      </Card>
      <Button mode="outlined" icon="logout" style={styles.button} onPress={() => void logout()}>
        Terminar sessão
      </Button>
    </Screen>
  );
}

const styles = StyleSheet.create({
  form: { gap: spacing.sm },
  error: { color: colors.error },
  button: { alignSelf: 'flex-start' },
});
