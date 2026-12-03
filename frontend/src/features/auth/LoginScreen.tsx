import FontAwesome6 from '@expo/vector-icons/FontAwesome6';
import { zodResolver } from '@hookform/resolvers/zod';
import { Link, useRouter } from 'expo-router';
import { useState } from 'react';
import { type Control, Controller, useForm } from 'react-hook-form';
import { Pressable, StyleSheet, TextInput, type TextInputProps, View } from 'react-native';
import { HelperText, Text } from 'react-native-paper';

import { Button } from '@/components/Button';
import { useAuth } from '@/contexts/AuthContext';
import { getErrorMessage } from '@/services/api/errors';
import { fontFamily } from '@/theme/fonts';
import { colors, radius, spacing, statusColors } from '@/theme/tokens';
import { readFieldValue } from '@/utils/autofill';
import { applyFieldErrors } from '@/utils/formErrors';

import { AuthLayout, useCompactAuth } from './AuthLayout';
import { type LoginForm, loginSchema } from './schemas';

const FIELD_IDS = { email: 'login-email', password: 'login-password' } as const;

function Notice({ tone, children }: { tone: 'warning' | 'danger'; children: string }) {
  const palette = statusColors[tone];
  return (
    <View style={[styles.notice, { backgroundColor: palette.background, borderLeftColor: palette.text }]} accessibilityRole="alert">
      <Text style={{ color: palette.text, fontSize: 13 }}>{children}</Text>
    </View>
  );
}

interface LoginFieldProps extends Omit<TextInputProps, 'value' | 'onChangeText'> {
  control: Control<LoginForm>;
  name: keyof LoginForm;
  label: string;
  icon: string;
  trailing?: React.ReactNode;
}

/**
 * Campo do login (GUIA-DE-ESTILO §4.2, variante login): 64 px, addon cinza
 * com ícone, campo #CCCCCC sem borda, texto 16 px. Rótulo acessível, não visível.
 */
function LoginField({ control, name, label, icon, trailing, ...props }: LoginFieldProps) {
  const [focused, setFocused] = useState(false);
  const compact = useCompactAuth();
  return (
    <Controller
      control={control}
      name={name}
      render={({ field: { onChange, onBlur, value }, fieldState: { error } }) => (
        <View>
          <View style={[styles.field, compact && styles.fieldCompact, focused && styles.fieldFocused, error && styles.fieldError]}>
            <View style={[styles.addon, compact && styles.addonCompact]}>
              <FontAwesome6 name={icon} size={18} color={colors.label} solid />
            </View>
            <TextInput
              accessibilityLabel={label}
              placeholder={label}
              placeholderTextColor={colors.label}
              value={value}
              onChangeText={onChange}
              onFocus={() => setFocused(true)}
              onBlur={() => {
                setFocused(false);
                onBlur();
              }}
              style={styles.input}
              {...props}
            />
            {trailing}
          </View>
          {error?.message ? (
            <HelperText type="error" visible style={styles.helper}>
              {error.message}
            </HelperText>
          ) : null}
        </View>
      )}
    />
  );
}

export function LoginScreen() {
  const { login, expired } = useAuth();
  const router = useRouter();
  const [formError, setFormError] = useState<string | null>(null);
  const [showPassword, setShowPassword] = useState(false);
  const compact = useCompactAuth();
  const { control, handleSubmit, setError, setValue, getValues, formState } = useForm<LoginForm>({
    resolver: zodResolver(loginSchema),
    defaultValues: { email: '', password: '' },
  });

  const submit = handleSubmit(async ({ email, password }) => {
    setFormError(null);
    try {
      await login(email, password);
      router.replace('/');
    } catch (error) {
      if (!applyFieldErrors(error, setError)) setFormError(getErrorMessage(error));
    }
  });

  const onSubmit = () => {
    // Credenciais preenchidas pelo browser não chegam ao formulário por eventos.
    for (const [name, id] of Object.entries(FIELD_IDS) as [keyof LoginForm, string][]) {
      const domValue = readFieldValue(id);
      if (domValue !== null && domValue !== getValues(name)) setValue(name, domValue);
    }
    return submit();
  };

  return (
    <AuthLayout
      title="Iniciar sessão"
      hideTitle
      footer={
        <Text style={styles.help}>
          Ainda não tem acesso? Peça ao administrador da oficina para criar o seu utilizador.
        </Text>
      }
    >
      {expired ? <Notice tone="warning">A sua sessão terminou. Inicie sessão novamente.</Notice> : null}
      <LoginField
        control={control}
        name="email"
        label="E-mail"
        icon="user"
        nativeID={FIELD_IDS.email}
        keyboardType="email-address"
        autoCapitalize="none"
        autoComplete="email"
        textContentType="emailAddress"
      />
      <LoginField
        control={control}
        name="password"
        label="Palavra-passe"
        icon="lock"
        nativeID={FIELD_IDS.password}
        secureTextEntry={!showPassword}
        autoComplete="current-password"
        textContentType="password"
        onSubmitEditing={() => void onSubmit()}
        trailing={
          <Pressable
            accessibilityRole="button"
            accessibilityLabel={showPassword ? 'Ocultar palavra-passe' : 'Mostrar palavra-passe'}
            onPress={() => setShowPassword(!showPassword)}
            style={styles.eye}
          >
            <FontAwesome6 name={showPassword ? 'eye-slash' : 'eye'} size={16} color={colors.label} solid />
          </Pressable>
        }
      />
      <Link href="/forgot-password" style={styles.forgot}>
        Esqueceu a palavra-passe?
      </Link>
      {formError ? <Notice tone="danger">{formError}</Notice> : null}
      <Button
        mode="contained"
        onPress={() => void onSubmit()}
        loading={formState.isSubmitting}
        disabled={formState.isSubmitting}
        buttonColor={colors.navy}
        textColor={colors.white}
        style={styles.button}
        contentStyle={compact ? styles.buttonContentCompact : styles.buttonContent}
        labelStyle={styles.buttonLabel}
      >
        Entrar
      </Button>
    </AuthLayout>
  );
}

const styles = StyleSheet.create({
  field: {
    flexDirection: 'row',
    alignItems: 'stretch',
    height: 64,
    borderRadius: radius.sm,
    backgroundColor: colors.borderStrong,
    overflow: 'hidden',
    borderWidth: 2,
    borderColor: 'transparent',
  },
  fieldCompact: { height: 52 },
  fieldFocused: { borderColor: colors.orange500 },
  fieldError: { borderColor: colors.error },
  addon: { width: 64, backgroundColor: colors.border, alignItems: 'center', justifyContent: 'center' },
  addonCompact: { width: 52 },
  input: {
    flex: 1,
    paddingHorizontal: 20,
    fontSize: 16,
    color: colors.ink,
    fontFamily: fontFamily(400),
    // Sem contorno nativo do browser: o foco é a borda laranja do campo.
    outlineStyle: 'none',
  } as object,
  eye: { width: 52, alignItems: 'center', justifyContent: 'center' },
  helper: { paddingHorizontal: 0 },
  forgot: {
    alignSelf: 'flex-end',
    color: colors.textMuted,
    fontStyle: 'italic',
    fontSize: 13,
    fontFamily: fontFamily(400),
    marginTop: -4,
  },
  notice: {
    paddingVertical: spacing.sm,
    paddingHorizontal: spacing.md,
    borderRadius: radius.sm,
    borderLeftWidth: 3,
  },
  button: { borderRadius: radius.sm, marginTop: spacing.sm },
  buttonContent: { height: 64 },
  buttonContentCompact: { height: 52 },
  buttonLabel: { fontSize: 17, letterSpacing: 3.7, fontFamily: fontFamily(600), fontWeight: '600' },
  help: { color: colors.textMuted, fontSize: 13, lineHeight: 19, textAlign: 'center' },
});
