import { PageHeader } from '@/components/PageHeader';
import { Screen } from '@/components/Screen';
import { useAuth } from '@/contexts/AuthContext';
import type { PanelKind, Role } from '@/types/api';

import { PanelView } from './PanelView';

const PANEL_FOR_ROLE: Record<Role, PanelKind> = {
  ADMIN: 'admin',
  RECEPTIONIST: 'reception',
  MECHANIC: 'mechanic',
};

/** Painel inicial: os indicadores do perfil de quem entrou. */
export function HomeScreen() {
  const { session } = useAuth();
  const user = session!.user;
  return (
    <Screen>
      <PageHeader title={`Olá, ${user.first_name || user.full_name}`} subtitle={session!.role_label} />
      <PanelView panel={PANEL_FOR_ROLE[session!.role]} />
    </Screen>
  );
}
