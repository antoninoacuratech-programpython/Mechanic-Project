import { useQuery } from '@tanstack/react-query';

import { getReadiness } from '@/services/api/system';

export const readinessQueryKey = ['system', 'readiness'] as const;

export function useReadiness() {
  return useQuery({
    queryKey: readinessQueryKey,
    queryFn: ({ signal }) => getReadiness(signal),
  });
}
