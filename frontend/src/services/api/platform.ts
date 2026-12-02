import type { CreatedInvitation, Paginated, Plan, PlatformTenant, SubscriptionWithUsage } from '@/types/api';

import { apiRequest } from './client';
import { endpoints, type PlatformTenantAction } from './endpoints';

export type PlanInput = Omit<Plan, 'id' | 'created_at'>;

export function listPlans(signal?: AbortSignal) {
  return apiRequest<Paginated<Plan>>(endpoints.platform.plans, {
    query: { page_size: 100 },
    signal,
  });
}

export function createPlan(input: PlanInput) {
  return apiRequest<Plan>(endpoints.platform.plans, { method: 'POST', body: input });
}

export function updatePlan(id: string, input: Partial<PlanInput>) {
  return apiRequest<Plan>(endpoints.platform.plan(id), { method: 'PATCH', body: input });
}

export function listTenants(search: string, signal?: AbortSignal) {
  return apiRequest<Paginated<PlatformTenant>>(endpoints.platform.tenants, {
    query: { page_size: 100, search, ordering: '-created_at' },
    signal,
  });
}

export function onboardTenant(input: {
  legal_name: string;
  trade_name: string;
  nif: string;
  email?: string;
  phone?: string;
  plan: string;
}) {
  return apiRequest<PlatformTenant>(endpoints.platform.tenants, { method: 'POST', body: input });
}

export function tenantUsage(id: string, signal?: AbortSignal) {
  return apiRequest<SubscriptionWithUsage>(endpoints.platform.tenantUsage(id), { signal });
}

export function runTenantAction(id: string, action: PlatformTenantAction, body?: object) {
  return apiRequest<PlatformTenant>(endpoints.platform.tenantAction(id, action), {
    method: 'POST',
    body,
  });
}

export function inviteOwner(id: string, email: string) {
  return apiRequest<CreatedInvitation>(endpoints.platform.inviteOwner(id), {
    method: 'POST',
    body: { email },
  });
}
