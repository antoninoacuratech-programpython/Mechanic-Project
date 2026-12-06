import type {
  GoodsReceipt,
  Paginated,
  PurchaseLineInput,
  PurchaseOrder,
  PurchaseOrderDetail,
  Supplier,
  SupplierInput,
} from '@/types/api';

import { apiRequest } from './client';
import { endpoints } from './endpoints';

export function listSuppliers(params: { search?: string; is_active?: string } = {}, signal?: AbortSignal) {
  return apiRequest<Paginated<Supplier>>(endpoints.purchasing.suppliers, { query: { page_size: 100, ...params }, signal });
}

export function saveSupplier(id: string | undefined, input: Partial<SupplierInput>) {
  return id
    ? apiRequest<Supplier>(endpoints.purchasing.supplier(id), { method: 'PATCH', body: input })
    : apiRequest<Supplier>(endpoints.purchasing.suppliers, { method: 'POST', body: input });
}

export function listPurchaseOrders(params: { status?: string; search?: string } = {}, signal?: AbortSignal) {
  return apiRequest<Paginated<PurchaseOrder>>(endpoints.purchasing.orders, { query: { page_size: 50, ...params }, signal });
}

export function getPurchaseOrder(id: string, signal?: AbortSignal) {
  return apiRequest<PurchaseOrderDetail>(endpoints.purchasing.order(id), { signal });
}

export interface PurchaseOrderInput {
  supplier: string;
  items?: PurchaseLineInput[];
  part_requests?: string[];
  expected_date?: string | null;
  notes?: string;
}

export function createPurchaseOrder(input: PurchaseOrderInput) {
  return apiRequest<PurchaseOrderDetail>(endpoints.purchasing.orders, { method: 'POST', body: input });
}

export function updatePurchaseOrder(id: string, input: Partial<PurchaseOrderInput>) {
  return apiRequest<PurchaseOrderDetail>(endpoints.purchasing.order(id), { method: 'PATCH', body: input });
}

export type PurchaseAction =
  | { action: 'submit'; body?: undefined }
  | { action: 'decide'; body: { approve: boolean; note?: string } }
  | { action: 'cancel'; body: { reason: string } };

export function actOnPurchaseOrder(id: string, { action, body }: PurchaseAction) {
  return apiRequest<PurchaseOrderDetail>(endpoints.purchasing.action(id, action), { method: 'POST', body: body ?? {} });
}

export interface ReceiveInput {
  lines: { item: string; quantity: string; unit_cost?: string }[];
  supplier_document?: string;
  notes?: string;
}

export function receiveGoods(id: string, input: ReceiveInput) {
  return apiRequest<GoodsReceipt>(endpoints.purchasing.action(id, 'receive'), { method: 'POST', body: input });
}
