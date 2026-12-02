import { useLocalSearchParams } from 'expo-router';

import { EmptyState } from '@/components/EmptyState';
import { PageHeader } from '@/components/PageHeader';
import { Screen } from '@/components/Screen';
import { PanelView } from '@/features/home/PanelView';
import type { PanelKind } from '@/types/api';

/** Rotas em português do menu → painel da API. */
const PANELS: Record<string, { panel: PanelKind; title: string; subtitle: string }> = {
  recepcao: { panel: 'reception', title: 'Painel da recepção', subtitle: 'Orçamentos, serviços e entregas.' },
  mecanico: { panel: 'mechanic', title: 'Painel dos mecânicos', subtitle: 'Trabalho em curso na oficina.' },
};

export default function PanelRoute() {
  const { panel } = useLocalSearchParams<{ panel: string }>();
  const config = PANELS[panel ?? ''];
  return (
    <Screen>
      {config ? (
        <>
          <PageHeader title={config.title} subtitle={config.subtitle} />
          <PanelView panel={config.panel} />
        </>
      ) : (
        <EmptyState icon="alert-circle-outline" title="Painel não encontrado" description="Escolha um painel no menu." />
      )}
    </Screen>
  );
}
