import { useQuery } from '@tanstack/react-query';

import { getPanel } from '@/services/api/dashboard';
import type { PanelKind } from '@/types/api';

export function usePanel(panel: PanelKind) {
  return useQuery({
    queryKey: ['panel', panel],
    queryFn: ({ signal }) => getPanel(panel, signal),
    // Os números mudam com o trabalho do dia: refresca ao voltar ao ecrã.
    staleTime: 15_000,
    refetchInterval: 60_000,
  });
}
