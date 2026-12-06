import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import {
  actOnInvoice,
  getCashSummary,
  getInvoice,
  getPayment,
  type InvoiceAction,
  type InvoiceFilters,
  issueInvoice,
  type IssueInvoiceInput,
  listDebts,
  listInvoices,
  listPayments,
  reversePayment,
} from '@/services/api/billing';

/** Cobranças mexem no estado de entrega das OS: invalida também as OS. */
function useInvalidate() {
  const client = useQueryClient();
  return () => {
    for (const key of ['billing', 'orders', 'panel']) void client.invalidateQueries({ queryKey: [key] });
  };
}

export function useInvoices(params: InvoiceFilters, enabled = true) {
  return useQuery({ queryKey: ['billing', 'invoices', params], queryFn: ({ signal }) => listInvoices(params, signal), enabled });
}

export function useInvoice(id: string) {
  return useQuery({ queryKey: ['billing', 'invoice', id], queryFn: ({ signal }) => getInvoice(id, signal), enabled: Boolean(id) });
}

export function useIssueInvoice() {
  const invalidate = useInvalidate();
  return useMutation({ mutationFn: (input: IssueInvoiceInput) => issueInvoice(input), onSuccess: invalidate });
}

export function useInvoiceAction() {
  const invalidate = useInvalidate();
  return useMutation({ mutationFn: ({ id, ...action }: { id: string } & InvoiceAction) => actOnInvoice(id, action), onSuccess: invalidate });
}

export function useReversePayment() {
  const invalidate = useInvalidate();
  return useMutation({ mutationFn: ({ id, reason }: { id: string; reason: string }) => reversePayment(id, reason), onSuccess: invalidate });
}

export function useDebts(enabled = true) {
  return useQuery({ queryKey: ['billing', 'debts'], queryFn: ({ signal }) => listDebts(signal), enabled });
}

export function usePayments(params: { date?: string; invoice?: string; search?: string }, enabled = true) {
  return useQuery({ queryKey: ['billing', 'payments', params], queryFn: ({ signal }) => listPayments(params, signal), enabled });
}

export function usePayment(id: string) {
  return useQuery({ queryKey: ['billing', 'payment', id], queryFn: ({ signal }) => getPayment(id, signal), enabled: Boolean(id) });
}

export function useCashSummary(date?: string, enabled = true) {
  return useQuery({ queryKey: ['billing', 'summary', date], queryFn: ({ signal }) => getCashSummary(date, signal), enabled });
}
