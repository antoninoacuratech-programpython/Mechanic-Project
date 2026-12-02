import { zodResolver } from '@hookform/resolvers/zod';
import { Link } from 'expo-router';
import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { StyleSheet } from 'react-native';
import { Text } from 'react-native-paper';

import { Button } from '@/components/Button';

import { FormTextField } from '@/components/FormTextField';
import { requestPasswordReset } from '@/services/api/auth';
import { getErrorMessage } from '@/services/api/errors';
import { colors } from '@/theme/tokens';

import { AuthLayout } from './AuthLayout';
import { type ForgotForm, forgotSchema } from './schemas';

export function ForgotPasswordScreen() {
  const [sent, setSent] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const { control, handleSubmit, formState } = useForm<ForgotForm>({
    resolver: zodResolver(forgotSchema),
    defaultValues: { email: '' },
  });

  const onSubmit = handleSubmit(async ({ email }) => {
    setFormError(null);
    try {
      await requestPasswordReset(email);
      setSent(true);
    } catch (error) {
      setFormError(getErrorMessage(error));
    }
  });

  return (
    <AuthLayout
      title="Recuperar palavra-passe"
      subtitle="Indique o e-mail da sua conta. Enviaremos um endereço para escolher uma nova palavra-passe."
    >
      {sent ? (
        // Mensagem igual exista ou não a conta: não revela e-mails registados.
        <Text variant="bodyLarge" accessibilityRole="alert">
          Se o e-mail estiver registado, receberá uma mensagem dentro de instantes. O endereço é
          válido durante 30 minutos.
        </Text>
      ) : (
        <>
          <FormTextField
            control={control}
            name="email"
            label="E-mail"
            keyboardType="email-address"
            autoCapitalize="none"
          />
          {formError ? <Text style={styles.error}>{formError}</Text> : null}
          <Button
            mode="contained"
            onPress={() => void onSubmit()}
            loading={formState.isSubmitting}
            disabled={formState.isSubmitting}
          >
            Enviar
          </Button>
        </>
      )}
      <Link href="/login" style={styles.link}>
        Voltar ao início de sessão
      </Link>
    </AuthLayout>
  );
}

const styles = StyleSheet.create({
  error: { color: colors.error },
  link: { color: colors.orange700, textAlign: 'center', fontWeight: '600' },
});
