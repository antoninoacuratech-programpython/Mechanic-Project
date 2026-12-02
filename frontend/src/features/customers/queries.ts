import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import {
  addContact,
  createCustomer,
  type CustomerListParams,
  getCustomer,
  listCustomers,
  removeContact,
  setCustomerActive,
  updateCustomer,
} from '@/services/api/customers';
import type { CustomerInput } from '@/types/api';

export const customerKeys = {
  all: ['customers'] as const,
  list: (params: CustomerListParams) => ['customers', 'list', params] as const,
  detail: (id: string) => ['customers', 'detail', id] as const,
};

export function useCustomers(params: CustomerListParams, enabled = true) {
  return useQuery({
    queryKey: customerKeys.list(params),
    queryFn: ({ signal }) => listCustomers(params, signal),
    enabled,
  });
}

export function useCustomer(id: string) {
  return useQuery({
    queryKey: customerKeys.detail(id),
    queryFn: ({ signal }) => getCustomer(id, signal),
  });
}

function useInvalidate() {
  const client = useQueryClient();
  return () => void client.invalidateQueries({ queryKey: customerKeys.all });
}

export function useSaveCustomer() {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: ({ id, input }: { id?: string; input: CustomerInput }) =>
      id ? updateCustomer(id, input) : createCustomer(input),
    onSuccess: invalidate,
  });
}

export function useSetCustomerActive() {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: ({ id, active }: { id: string; active: boolean }) => setCustomerActive(id, active),
    onSuccess: invalidate,
  });
}

export function useAddContact() {
  const invalidate = useInvalidate();
  return useMutation({ mutationFn: addContact, onSuccess: invalidate });
}

export function useRemoveContact() {
  const invalidate = useInvalidate();
  return useMutation({ mutationFn: removeContact, onSuccess: invalidate });
}
