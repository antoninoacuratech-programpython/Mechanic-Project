import { useRouter } from 'expo-router';
import { useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { List, Text } from 'react-native-paper';

import { Button } from '@/components/Button';

import { StatusChip } from '@/components/StatusChip';
import { useAuth } from '@/contexts/AuthContext';
import { useFeedback } from '@/contexts/FeedbackContext';
import { colors, radius } from '@/theme/tokens';

import { AuthLayout } from './AuthLayout';

/** Escolha da empresa activa quando o utilizador pertence a várias (ADR-0005). */
export function SelectTenantScreen() {
  const { session, selectTenant, logout } = useAuth();
  const { notifyError } = useFeedback();
  const router = useRouter();
  const [busyId, setBusyId] = useState<string | null>(null);

  const choose = async (membershipId: string) => {
    setBusyId(membershipId);
    try {
      await selectTenant(membershipId);
      router.replace('/');
    } catch (error) {
      notifyError(error);
    } finally {
      setBusyId(null);
    }
  };

  return (
    <AuthLayout title="Escolha a empresa" subtitle="A sua conta está associada a várias empresas.">
      <View style={styles.list}>
        {session?.memberships.map((membership) => (
          <List.Item
            key={membership.id}
            title={membership.tenant.trade_name}
            description={membership.role_label}
            style={styles.item}
            disabled={!membership.available || busyId !== null}
            onPress={() => void choose(membership.id)}
            left={(props) => <List.Icon {...props} icon="office-building-outline" />}
            right={() =>
              membership.available ? (
                busyId === membership.id ? (
                  <Text style={styles.wait}>A entrar…</Text>
                ) : (
                  <List.Icon icon="chevron-right" />
                )
              ) : (
                <StatusChip label="Suspensa" tone="danger" />
              )
            }
          />
        ))}
      </View>
      <Button onPress={() => void logout()}>Terminar sessão</Button>
    </AuthLayout>
  );
}

const styles = StyleSheet.create({
  list: { gap: 8 },
  item: { borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm },
  wait: { alignSelf: 'center', color: colors.textMuted },
});
