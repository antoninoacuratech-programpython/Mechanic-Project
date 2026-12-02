import type {
  CatalogItem,
  DecisionChannel,
  LineInput,
  OrderCreateInput,
  OrderStatus,
  OrderTask,
  Paginated,
  Priority,
  Quote,
  QuoteCreateInput,
  QuoteDetail,
  ServiceCategory,
  ServiceOrder,
  ServiceOrderDetail,
} from '@/types/api';

import { apiRequest } from './client';
import { endpoints } from './endpoints';

// --- Catálogo ------------------------------------------------------------------

export function listCatalog(
  params: { search?: string; is_active?: boolean; category?: string } = {},
  signal?: AbortSignal,
) {
  return apiRequest<Paginated<CatalogItem>>(endpoints.catalog.items, {
    query: { page_size: 100, ...params },
    signal,
  });
}

export function listServiceCategories(signal?: AbortSignal) {
  return apiRequest<Paginated<ServiceCategory>>(endpoints.catalog.categories, {
    query: { page_size: 100 },
    signal,
  });
}

export function saveServiceCategory(id: string | undefined, name: string) {
  return id
    ? apiRequest<ServiceCategory>(endpoints.catalog.category(id), { method: 'PATCH', body: { name } })
    : apiRequest<ServiceCategory>(endpoints.catalog.categories, { method: 'POST', body: { name } });
}

export interface CatalogInput {
  category?: string | null;
  name?: string;
  code?: string;
  default_price?: string;
  estimated_hours?: string | null;
  is_active?: boolean;
}

export function saveCatalogItem(id: string | undefined, input: CatalogInput) {
  return id
    ? apiRequest<CatalogItem>(endpoints.catalog.item(id), { method: 'PATCH', body: input })
    : apiRequest<CatalogItem>(endpoints.catalog.items, { method: 'POST', body: input });
}

// --- Orçamentos ----------------------------------------------------------------

export interface QuoteListParams {
  search?: string;
  status?: string;
  service_order?: string;
  diagnostic?: string;
}

export function listQuotes(params: QuoteListParams = {}, signal?: AbortSignal) {
  return apiRequest<Paginated<Quote>>(endpoints.quotes.list, { query: { page_size: 50, ...params }, signal });
}

export function getQuote(id: string, signal?: AbortSignal) {
  return apiRequest<QuoteDetail>(endpoints.quotes.detail(id), { signal });
}

export function createQuote(input: QuoteCreateInput) {
  return apiRequest<QuoteDetail>(endpoints.quotes.list, { method: 'POST', body: input });
}

export function updateQuote(id: string, input: { valid_until?: string; notes?: string; items?: LineInput[] }) {
  return apiRequest<QuoteDetail>(endpoints.quotes.detail(id), { method: 'PATCH', body: input });
}

export function sendQuote(id: string) {
  return apiRequest<QuoteDetail>(endpoints.quotes.send(id), { method: 'POST' });
}

export interface DecisionInput {
  approve: boolean;
  channel: DecisionChannel;
  decided_by_name?: string;
  reason?: string;
}

export function decideQuote(id: string, input: DecisionInput) {
  return apiRequest<QuoteDetail>(endpoints.quotes.decide(id), { method: 'POST', body: input });
}

export function createOrderFromQuote(id: string, input: { mileage_in?: number; priority?: Priority }) {
  return apiRequest<ServiceOrderDetail>(endpoints.quotes.createOrder(id), { method: 'POST', body: input });
}

// --- Ordens de serviço ----------------------------------------------------------

export interface OrderListParams {
  search?: string;
  status?: string;
  vehicle?: string;
}

export function listOrders(params: OrderListParams = {}, signal?: AbortSignal) {
  return apiRequest<Paginated<ServiceOrder>>(endpoints.orders.list, { query: { page_size: 50, ...params }, signal });
}

export function getOrder(id: string, signal?: AbortSignal) {
  return apiRequest<ServiceOrderDetail>(endpoints.orders.detail(id), { signal });
}

export function createOrder(input: OrderCreateInput) {
  return apiRequest<ServiceOrderDetail>(endpoints.orders.list, { method: 'POST', body: input });
}

export function updateOrder(
  id: string,
  input: { priority?: Priority; promised_at?: string | null; responsible?: string | null; customer_notes?: string; internal_notes?: string },
) {
  return apiRequest<ServiceOrderDetail>(endpoints.orders.detail(id), { method: 'PATCH', body: input });
}

export function transitionOrder(id: string, input: { to: OrderStatus; reason?: string; mileage_out?: number }) {
  return apiRequest<ServiceOrderDetail>(endpoints.orders.transition(id), { method: 'POST', body: input });
}

export interface PartMoveInput {
  lines: { item: string; quantity: string }[];
  reason?: string;
}

/** Saída (`issue-parts`) ou devolução (`return-parts`) de peças da OS (RF-SOR-10). */
export function moveOrderParts(id: string, action: 'issue-parts' | 'return-parts', input: PartMoveInput) {
  return apiRequest<ServiceOrderDetail>(endpoints.orders.parts(id, action), { method: 'POST', body: input });
}

export function reopenOrder(id: string, reason: string) {
  return apiRequest<ServiceOrderDetail>(endpoints.orders.reopen(id), { method: 'POST', body: { reason } });
}

// --- Tarefas ---------------------------------------------------------------------

export function listTasks(params: { service_order?: string; status?: string } = {}, signal?: AbortSignal) {
  return apiRequest<Paginated<OrderTask>>(endpoints.tasks.list, { query: { page_size: 100, ...params }, signal });
}

export function createTask(input: { service_order: string; mechanic: string; title: string; estimated_hours?: string | null }) {
  return apiRequest<OrderTask>(endpoints.tasks.list, { method: 'POST', body: input });
}

export function deleteTask(id: string) {
  return apiRequest<void>(endpoints.tasks.detail(id), { method: 'DELETE' });
}

export function workOnTask(id: string, action: 'start' | 'pause' | 'complete') {
  return apiRequest<OrderTask>(endpoints.tasks.action(id, action), { method: 'POST' });
}
