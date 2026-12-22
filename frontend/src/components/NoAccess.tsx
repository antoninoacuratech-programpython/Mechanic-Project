import { EmptyState } from './EmptyState';
import { PageHeader } from './PageHeader';
import { Screen } from './Screen';

/** Ecrã que o perfil da sessão não pode abrir. */
export function NoAccess() {
  return (
    <Screen>
      <PageHeader title="Sem acesso" />
      <EmptyState icon="lock-outline" title="O seu perfil não tem acesso a esta página" description="Se precisar dela, fale com o administrador da oficina." />
    </Screen>
  );
}
