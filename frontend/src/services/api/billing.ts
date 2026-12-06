import type { CashSummary, Debt, Invoice, InvoiceDetail, Paginated, Payment, PaymentMethod } from '@/types/api';

import { apiRequest } from './client';
import { endpoints } from './endpoints';

export interface InvoiceFilters {
  status?: string;
  service_order?: string;
  customer?: string;
  search?: string;
}

export function listInvoices(params: InvoiceFilters = {}, signal?: AbortSignal) {
  return apiRequest<Paginated<Invoice>>(endpoints.billing.invoices, { query: { page_size: 50, ...params }, signal });
}

export function getInvoice(id: string, signal?: AbortSignal) {
  return apiRequest<InvoiceDetail>(endpoints.billing.invoice(id), { signal });
}

export interface IssueInvoiceInput {
  service_order: string;
  due_date?: string | null;
  notes?: string;
  fiscal_number?: string;
}

export function issueInvoice(input: IssueInvoiceInput) {
  return apiRequest<InvoiceDetail>(endpoints.billing.invoices, { method: 'POST', body: input });
}

export interface PaymentInput {
  amount: string;
  method: PaymentMethod;
  reference?: string;
  notes?: string;
}

export type InvoiceAction =
  | { action: 'pay'; body: PaymentInput }
  | { action: 'fiscal-number'; body: { fiscal_number: string } }
  | { action: 'credit'; body: { reason: string; due_date?: string | null } }
  | { action: 'cancel'; body: { reason: string } };

export function actOnInvoice(id: string, { action, body }: InvoiceAction) {
  return apiRequest<InvoiceDetail>(endpoints.billing.invoiceAction(id, action), { method: 'POST', body });
}

export function listDebts(signal?: AbortSignal) {
  return apiRequest<Debt[]>(endpoints.billing.debts, { signal });
}

export function listPayments(params: { date?: string; invoice?: string; method?: string; search?: string } = {}, signal?: AbortSignal) {
  return apiRequest<Paginated<Payment>>(endpoints.billing.payments, { query: { page_size: 100, ...params }, signal });
}

export function getPayment(id: string, signal?: AbortSignal) {
  return apiRequest<Payment>(endpoints.billing.payment(id), { signal });
}

export function reversePayment(id: string, reason: string) {
  return apiRequest<Payment>(endpoints.billing.reverse(id), { method: 'POST', body: { reason } });
}

export function getCashSummary(date?: string, signal?: AbortSignal) {
  return apiRequest<CashSummary>(endpoints.billing.summary, { query: date ? { date } : {}, signal });
}
