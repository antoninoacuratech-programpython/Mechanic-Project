import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { companyKeys } from '@/features/company/queries';
import {
  createWorkshop,
  listWorkshops,
  setWorkshopActive,
  updateWorkshop,
} from '@/services/api/workshops';
import type { WorkshopInput } from '@/types/api';

export const workshopKeys = {
  all: ['workshops'] as const,
  list: (search: string) => ['workshops', 'list', search] as const,
};

export function useWorkshops(search = '') {
  return useQuery({
    queryKey: workshopKeys.list(search),
    queryFn: ({ signal }) => listWorkshops({ search }, signal),
  });
}

function useInvalidateWorkshops() {
  const client = useQueryClient();
  return () => {
    void client.invalidateQueries({ queryKey: workshopKeys.all });
    // A utilização do plano (oficinas activas) muda com estas operações.
    void client.invalidateQueries({ queryKey: companyKeys.subscription });
  };
}

export function useSaveWorkshop() {
  const invalidate = useInvalidateWorkshops();
  return useMutation({
    mutationFn: ({ id, input }: { id?: string; input: WorkshopInput }) =>
      id ? updateWorkshop(id, input) : createWorkshop(input),
    onSuccess: invalidate,
  });
}

export function useSetWorkshopActive() {
  const invalidate = useInvalidateWorkshops();
  return useMutation({
    mutationFn: ({ id, active }: { id: string; active: boolean }) => setWorkshopActive(id, active),
    onSuccess: invalidate,
  });
}
