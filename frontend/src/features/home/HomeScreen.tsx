import { useRouter } from 'expo-router';
import { StyleSheet, View } from 'react-native';

import { Button } from '@/components/Button';
import { PageHeader } from '@/components/PageHeader';
import { Screen } from '@/components/Screen';
import { SectionCard } from '@/components/SectionCard';
import { useAuth, usePermission } from '@/contexts/AuthContext';
import { menuFor } from '@/navigation/menu';
import { AppIcon } from '@/theme/icons';
import { colors, spacing } from '@/theme/tokens';
import type { PanelKind, Role } from '@/types/api';

import { PanelView } from './PanelView';

// Perfis sem painel de indicadores próprio mostram atalhos para os seus módulos.
const PANEL_FOR_ROLE: Partial<Record<Role, PanelKind>> = {
  ADMIN: 'admin',
  MANAGER: 'admin',
  RECEPTIONIST: 'reception',
  WORKSHOP_CHIEF: 'mechanic',
  MECHANIC: 'mechanic',
};

function Shortcuts({ permissions }: { permissions: readonly string[] }) {
  const router = useRouter();
  const items = menuFor(permissions).filter((item) => item.group !== 'Painéis' && item.group !== 'Conta');
  return (
    <SectionCard title="Os seus módulos" icon="grip">
      <View style={styles.shortcuts}>
        {items.map((item) => (
          <Button key={item.path} mode="outlined" onPress={() => router.navigate(item.href)} icon={() => <AppIcon name={item.icon} size={14} color={colors.navy} />}>
            {item.label}
          </Button>
        ))}
      </View>
    </SectionCard>
  );
}

/** Painel inicial: os indicadores do perfil de quem entrou. */
export function HomeScreen() {
  const router = useRouter();
  const { session } = useAuth();
  const canReceive = usePermission('service_orders.manage');
  const user = session!.user;
  const today = new Date().toLocaleDateString('pt-PT', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' });
  const panel = PANEL_FOR_ROLE[session!.role];
  return (
    <Screen>
      <PageHeader
        title={`Olá, ${user.first_name || user.full_name}`}
        subtitle={today.charAt(0).toUpperCase() + today.slice(1)}
        actions={
          canReceive ? (
            <Button mode="contained" icon="plus" onPress={() => router.navigate('/atendimento')}>
              Novo atendimento
            </Button>
          ) : null
        }
      />
      {panel ? <PanelView panel={panel} /> : <Shortcuts permissions={session!.permissions} />}
    </Screen>
  );
}

const styles = StyleSheet.create({
  shortcuts: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
});
