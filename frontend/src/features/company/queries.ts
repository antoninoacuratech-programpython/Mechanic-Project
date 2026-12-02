import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { getOficina, updateOficina } from '@/services/api/dashboard';
import type { OficinaInput } from '@/types/api';

export const oficinaKeys = { detail: ['oficina'] as const };

export function useOficina() {
  return useQuery({ queryKey: oficinaKeys.detail, queryFn: ({ signal }) => getOficina(signal) });
}

export function useUpdateOficina() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (input: OficinaInput) => updateOficina(input),
    onSuccess: (oficina) => client.setQueryData(oficinaKeys.detail, oficina),
  });
}
