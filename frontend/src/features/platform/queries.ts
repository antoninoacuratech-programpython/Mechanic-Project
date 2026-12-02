import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import type { PlatformTenantAction } from '@/services/api/endpoints';
import {
  createPlan,
  inviteOwner,
  listPlans,
  listTenants,
  onboardTenant,
  type PlanInput,
  runTenantAction,
  updatePlan,
} from '@/services/api/platform';

export const platformKeys = {
  plans: ['platform', 'plans'] as const,
  tenants: (search: string) => ['platform', 'tenants', search] as const,
};

export function usePlans() {
  return useQuery({ queryKey: platformKeys.plans, queryFn: ({ signal }) => listPlans(signal) });
}

export function usePlatformTenants(search: string) {
  return useQuery({
    queryKey: platformKeys.tenants(search),
    queryFn: ({ signal }) => listTenants(search, signal),
  });
}

function useInvalidatePlatform() {
  const client = useQueryClient();
  return () => void client.invalidateQueries({ queryKey: ['platform'] });
}

export function useSavePlan() {
  const invalidate = useInvalidatePlatform();
  return useMutation({
    mutationFn: ({ id, input }: { id?: string; input: PlanInput }) =>
      id ? updatePlan(id, input) : createPlan(input),
    onSuccess: invalidate,
  });
}

export function useOnboardTenant() {
  const invalidate = useInvalidatePlatform();
  return useMutation({ mutationFn: onboardTenant, onSuccess: invalidate });
}

export function useTenantAction() {
  const invalidate = useInvalidatePlatform();
  return useMutation({
    mutationFn: ({ id, action, body }: { id: string; action: PlatformTenantAction; body?: object }) =>
      runTenantAction(id, action, body),
    onSuccess: invalidate,
  });
}

export function useInviteOwner() {
  const invalidate = useInvalidatePlatform();
  return useMutation({
    mutationFn: ({ id, email }: { id: string; email: string }) => inviteOwner(id, email),
    onSuccess: invalidate,
  });
}
