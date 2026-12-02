import type { Company, SubscriptionWithUsage, TenantSettings } from '@/types/api';

import { apiRequest } from './client';
import { endpoints } from './endpoints';

export type CompanyUpdate = Partial<Pick<Company, 'legal_name' | 'trade_name' | 'email' | 'phone'>> & {
  settings?: Partial<
    Pick<TenantSettings, 'timezone' | 'default_vat_rate' | 'allow_negative_stock' | 'quote_validity_days'>
  >;
};

export function getCompany(signal?: AbortSignal) {
  return apiRequest<Company>(endpoints.company.detail, { signal });
}

export function updateCompany(input: CompanyUpdate) {
  return apiRequest<Company>(endpoints.company.detail, { method: 'PATCH', body: input });
}

export function getCompanySubscription(signal?: AbortSignal) {
  return apiRequest<SubscriptionWithUsage>(endpoints.company.subscription, { signal });
}
