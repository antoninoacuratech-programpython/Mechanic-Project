import type {
  Customer,
  CustomerContact,
  CustomerDetail,
  CustomerInput,
  Paginated,
} from '@/types/api';

import { apiRequest } from './client';
import { endpoints } from './endpoints';

export interface CustomerListParams {
  search?: string;
  is_active?: boolean;
  page_size?: number;
}

export function listCustomers(params: CustomerListParams = {}, signal?: AbortSignal) {
  return apiRequest<Paginated<Customer>>(endpoints.customers.list, {
    query: { page_size: 50, ...params },
    signal,
  });
}

export function getCustomer(id: string, signal?: AbortSignal) {
  return apiRequest<CustomerDetail>(endpoints.customers.detail(id), { signal });
}

export function createCustomer(input: CustomerInput) {
  return apiRequest<Customer>(endpoints.customers.list, { method: 'POST', body: input });
}

export function updateCustomer(id: string, input: CustomerInput) {
  return apiRequest<Customer>(endpoints.customers.detail(id), { method: 'PATCH', body: input });
}

export function setCustomerActive(id: string, active: boolean) {
  return apiRequest<Customer>(
    active ? endpoints.customers.activate(id) : endpoints.customers.deactivate(id),
    { method: 'POST' },
  );
}

export function addContact(input: { customer: string; name: string; role?: string; phone?: string; email?: string }) {
  return apiRequest<CustomerContact>(endpoints.customers.contacts, { method: 'POST', body: input });
}

export function removeContact(id: string) {
  return apiRequest<void>(endpoints.customers.contact(id), { method: 'DELETE' });
}
