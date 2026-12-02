import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { type CompanyUpdate, getCompany, getCompanySubscription, updateCompany } from '@/services/api/company';

export const companyKeys = {
  detail: ['company'] as const,
  subscription: ['company', 'subscription'] as const,
};

export function useCompany() {
  return useQuery({ queryKey: companyKeys.detail, queryFn: ({ signal }) => getCompany(signal) });
}

export function useCompanySubscription(enabled = true) {
  return useQuery({
    queryKey: companyKeys.subscription,
    queryFn: ({ signal }) => getCompanySubscription(signal),
    enabled,
  });
}

export function useUpdateCompany() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (input: CompanyUpdate) => updateCompany(input),
    onSuccess: (company) => client.setQueryData(companyKeys.detail, company),
  });
}
