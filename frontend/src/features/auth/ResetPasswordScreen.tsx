import { zodResolver } from '@hookform/resolvers/zod';
import { Link, useLocalSearchParams } from 'expo-router';
import { useEffect, useState } from 'react';
import { useForm } from 'react-hook-form';
import { Platform, StyleSheet } from 'react-native';
import { Text } from 'react-native-paper';

import { Button } from '@/components/Button';

import { FormTextField } from '@/components/FormTextField';
import { resetPassword } from '@/services/api/auth';
import { getErrorMessage } from '@/services/api/errors';
import { colors } from '@/theme/tokens';
import { applyFieldErrors } from '@/utils/formErrors';

import { AuthLayout } from './AuthLayout';
import { type ResetForm, resetSchema } from './schemas';

export function ResetPasswordScreen() {
  const params = useLocalSearchParams<{ uid?: string; token?: string }>();
  // Guarda o uid/token da ligação uma vez e retira-os do URL: não ficam no
  // histórico do browser nem seguem no cabeçalho Referer para outros sites.
  const [{ uid, token }] = useState(() => ({ uid: params.uid ?? '', token: params.token ?? '' }));
  useEffect(() => {
    if (Platform.OS === 'web' && typeof window !== 'undefined' && window.location.search) {
      window.history.replaceState(window.history.state, '', window.location.pathname);
    }
  }, []);
  const [done, setDone] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const { control, handleSubmit, setError, formState } = useForm<ResetForm>({
    resolver: zodResolver(resetSchema),
    defaultValues: { new_password: '', confirm_password: '' },
  });

  const onSubmit = handleSubmit(async ({ new_password }) => {
    setFormError(null);
    try {
      await resetPassword(uid, token, new_password);
      setDone(true);
    } catch (error) {
      if (!applyFieldErrors(error, setError)) setFormError(getErrorMessage(error));
    }
  });

  return (
    <AuthLayout title="Nova palavra-passe">
      {done ? (
        <Text variant="bodyLarge" accessibilityRole="alert">
          Palavra-passe alterada. Por segurança, todas as sessões abertas foram terminadas.
        </Text>
      ) : (
        <>
          <FormTextField control={control} name="new_password" label="Nova palavra-passe" secureTextEntry />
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
            disabled={formState.isSubmitting || !uid || !token}
          >
            Guardar
          </Button>
        </>
      )}
      <Link href="/login" style={styles.link}>
        Ir para o início de sessão
      </Link>
    </AuthLayout>
  );
}

const styles = StyleSheet.create({
  error: { color: colors.error },
  link: { color: colors.orange700, textAlign: 'center', fontWeight: '600' },
});
