import { useEffect, useState } from 'react';
import { ScrollView, StyleSheet, View } from 'react-native';
import { Divider, Portal, Text } from 'react-native-paper';

import { Dialog, TextInput } from '@/components/paper';
import { Button } from '@/components/Button';
import { RoleRadioGroup } from '@/components/RoleRadioGroup';
import { assignableRoles } from '@/constants/roles';
import { useAuth } from '@/contexts/AuthContext';
import { useFeedback } from '@/contexts/FeedbackContext';
import { getErrorMessage } from '@/services/api/errors';
import { colors, spacing } from '@/theme/tokens';
import type { Role, TeamMember } from '@/types/api';

import { useCreateMember, useUpdateMember } from './queries';

interface Props {
  visible: boolean;
  /** Utilizador a editar; `null` cria um novo. */
  member: TeamMember | null;
  /** Perfil sugerido ao criar (ex.: a partir do separador "Recepcionistas"). */
  defaultRole?: Role;
  onDismiss: () => void;
}

/** Criar ou editar um utilizador: nome, contacto, perfil e palavra-passe. */
export function MemberDialog({ visible, member, defaultRole = 'RECEPTIONIST', onDismiss }: Props) {
  const { session } = useAuth();
  const create = useCreateMember();
  const update = useUpdateMember();
  const { notify } = useFeedback();
  const creating = member === null;

  const [firstName, setFirstName] = useState('');
  const [lastName, setLastName] = useState('');
  const [email, setEmail] = useState('');
  const [phone, setPhone] = useState('');
  const [password, setPassword] = useState('');
  const [role, setRole] = useState<Role>(defaultRole);
  const [discountLimit, setDiscountLimit] = useState('0');
  // Só a Recepção tem limite: a Direcção aprova descontos e os outros perfis não orçamentam.
  const hasDiscountLimit = role === 'RECEPTIONIST';
  const [formError, setFormError] = useState<string | null>(null);

  useEffect(() => {
    if (!visible) return;
    setFirstName(member?.first_name ?? '');
    setLastName(member?.last_name ?? '');
    setEmail(member?.email ?? '');
    setPhone(member?.phone ?? '');
    setPassword('');
    setRole(member?.role ?? defaultRole);
    setDiscountLimit(String(Number(member?.discount_limit ?? 0)));
    setFormError(null);
  }, [visible, member, defaultRole]);

  const save = async () => {
    setFormError(null);
    if (!firstName.trim()) return setFormError('Indique o nome.');
    if (creating && !email.trim()) return setFormError('Indique o e-mail de acesso.');
    if (creating && password.length < 10) {
      return setFormError('A palavra-passe tem de ter pelo menos 10 caracteres.');
    }
    if (!creating && password && password.length < 10) {
      return setFormError('A nova palavra-passe tem de ter pelo menos 10 caracteres.');
    }
    const limit = Number(discountLimit.replace(',', '.'));
    if (hasDiscountLimit && (Number.isNaN(limit) || limit < 0 || limit > 100)) {
      return setFormError('O limite de desconto é uma percentagem entre 0 e 100.');
    }
    const limitInput = hasDiscountLimit ? { discount_limit: limit.toFixed(2) } : {};
    try {
      if (creating) {
        await create.mutateAsync({
          email: email.trim(),
          password,
          role,
          first_name: firstName.trim(),
          last_name: lastName.trim(),
          phone: phone.trim(),
          ...limitInput,
        });
        notify('Utilizador criado. Já pode entrar com o e-mail e a palavra-passe definidos.');
      } else {
        await update.mutateAsync({
          id: member.id,
          first_name: firstName.trim(),
          last_name: lastName.trim(),
          phone: phone.trim(),
          ...(role !== member.role ? { role } : {}),
          ...(password ? { password } : {}),
          ...limitInput,
        });
        notify(password || role !== member.role ? 'Utilizador actualizado: terá de voltar a entrar.' : 'Utilizador actualizado.');
      }
      onDismiss();
    } catch (error) {
      setFormError(getErrorMessage(error));
    }
  };

  const saving = create.isPending || update.isPending;

  return (
    <Portal>
      <Dialog visible={visible} onDismiss={onDismiss} style={styles.dialog}>
        <Dialog.Title>{creating ? 'Novo utilizador' : member.full_name}</Dialog.Title>
        <Dialog.ScrollArea style={styles.scrollArea}>
          <ScrollView contentContainerStyle={styles.form}>
            <View style={styles.row}>
              <TextInput mode="outlined" label="Nome *" value={firstName} onChangeText={setFirstName} style={styles.flex} />
              <TextInput mode="outlined" label="Apelido" value={lastName} onChangeText={setLastName} style={styles.flex} />
            </View>
            <TextInput
              mode="outlined"
              label="E-mail de acesso *"
              value={email}
              onChangeText={setEmail}
              autoCapitalize="none"
              keyboardType="email-address"
              disabled={!creating}
            />
            <TextInput mode="outlined" label="Telefone" value={phone} onChangeText={setPhone} keyboardType="phone-pad" />
            <TextInput
              mode="outlined"
              label={creating ? 'Palavra-passe *' : 'Nova palavra-passe (opcional)'}
              value={password}
              onChangeText={setPassword}
              secureTextEntry
              autoComplete="new-password"
            />
            <Divider />
            <Text variant="labelLarge">Perfil</Text>
            <RoleRadioGroup value={role} onChange={setRole} allowed={assignableRoles(session?.role)} />
            {hasDiscountLimit ? (
              <TextInput
                mode="outlined"
                label="Limite de desconto sem aprovação (%)"
                value={discountLimit}
                onChangeText={setDiscountLimit}
                keyboardType="decimal-pad"
              />
            ) : null}
            {formError ? <Text style={styles.error}>{formError}</Text> : null}
          </ScrollView>
        </Dialog.ScrollArea>
        <Dialog.Actions>
          <Button onPress={onDismiss}>Cancelar</Button>
          <Button mode="contained" onPress={() => void save()} loading={saving} disabled={saving}>
            {creating ? 'Criar' : 'Guardar'}
          </Button>
        </Dialog.Actions>
      </Dialog>
    </Portal>
  );
}

const styles = StyleSheet.create({
  dialog: { maxWidth: 560, width: '92%', alignSelf: 'center', maxHeight: '90%' },
  scrollArea: { paddingHorizontal: 0 },
  form: { gap: spacing.md, padding: spacing.lg },
  row: { flexDirection: 'row', gap: spacing.md, flexWrap: 'wrap' },
  flex: { flex: 1, minWidth: 180 },
  error: { color: colors.error },
});
