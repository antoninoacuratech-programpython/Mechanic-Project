import type { ComponentProps, ReactNode } from 'react';
import { type Control, Controller, type FieldValues, type Path } from 'react-hook-form';
import { StyleSheet, View } from 'react-native';
import { HelperText, Text, TextInput } from 'react-native-paper';

import { colors, spacing } from '@/theme/tokens';

type TextInputProps = Omit<
  ComponentProps<typeof TextInput>,
  'value' | 'onChangeText' | 'error' | 'label'
>;

interface FormTextFieldProps<T extends FieldValues> extends TextInputProps {
  control: Control<T>;
  name: Path<T>;
  label: string;
  hint?: string;
  /** Conteúdo à direita do rótulo (ex.: ligação "Esqueceu-se da palavra-passe?"). */
  labelAction?: ReactNode;
}

/**
 * Campo de texto ligado ao React Hook Form, com erro e ajuda por baixo.
 *
 * O rótulo fica fixo acima do campo (não flutua dentro dele): o preenchimento
 * automático do browser não avisa o React e um rótulo flutuante ficaria por cima
 * do valor preenchido.
 */
export function FormTextField<T extends FieldValues>({
  control,
  name,
  label,
  hint,
  labelAction,
  disabled,
  ...inputProps
}: FormTextFieldProps<T>) {
  return (
    <Controller
      control={control}
      name={name}
      render={({ field: { onChange, onBlur, value }, fieldState: { error } }) => (
        <View style={styles.field}>
          <View style={styles.labelRow}>
            <Text variant="labelLarge" style={[styles.label, disabled && styles.labelDisabled]}>
              {label}
            </Text>
            {labelAction}
          </View>
          <TextInput
            mode="outlined"
            dense
            accessibilityLabel={label}
            value={value === null || value === undefined ? '' : String(value)}
            onChangeText={onChange}
            onBlur={onBlur}
            error={Boolean(error)}
            disabled={disabled}
            // §4.2: borda #CCCCCC, foco laranja.
            outlineColor={colors.borderStrong}
            activeOutlineColor={colors.orange500}
            {...inputProps}
          />
          {error?.message ? (
            <HelperText type="error" visible>
              {error.message}
            </HelperText>
          ) : hint ? (
            <HelperText type="info" visible>
              {hint}
            </HelperText>
          ) : null}
        </View>
      )}
    />
  );
}

const styles = StyleSheet.create({
  field: { gap: spacing.xs },
  labelRow: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  label: { color: colors.text },
  labelDisabled: { color: colors.textMuted },
});
