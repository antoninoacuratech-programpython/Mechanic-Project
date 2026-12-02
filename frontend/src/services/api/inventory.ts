import type {
  Paginated,
  Part,
  PartCategory,
  PartDetail,
  PartInput,
  StockCount,
  StockCountDetail,
  StockLevel,
  StockMovement,
  Tool,
  ToolInput,
} from '@/types/api';

import { apiRequest } from './client';
import { endpoints } from './endpoints';

const e = endpoints.inventory;

// --- Categorias e peças ------------------------------------------------------------

export function listPartCategories(signal?: AbortSignal) {
  return apiRequest<Paginated<PartCategory>>(e.categories, { query: { page_size: 100 }, signal });
}

export function createPartCategory(name: string) {
  return apiRequest<PartCategory>(e.categories, { method: 'POST', body: { name } });
}

export interface PartListParams {
  search?: string;
  category?: string;
  is_active?: boolean;
  workshop?: string;
}

export function listParts(params: PartListParams = {}, signal?: AbortSignal) {
  return apiRequest<Paginated<Part>>(e.parts, { query: { page_size: 50, ...params }, signal });
}

export function getPart(id: string, signal?: AbortSignal) {
  return apiRequest<PartDetail>(e.part(id), { signal });
}

export function savePart(id: string | undefined, input: PartInput) {
  return id
    ? apiRequest<PartDetail>(e.part(id), { method: 'PATCH', body: input })
    : apiRequest<PartDetail>(e.parts, { method: 'POST', body: input });
}

export interface ReceiveInput {
  workshop: string;
  quantity: string;
  unit_cost: string;
  reason?: string;
}

export interface AdjustInput {
  workshop: string;
  delta: string;
  reason: string;
}

export interface TransferInput {
  source: string;
  target: string;
  quantity: string;
  reason?: string;
}

export interface LevelInput {
  workshop: string;
  min_stock?: string | null;
  location?: string;
}

export type StockAction =
  | { action: 'receive'; input: ReceiveInput }
  | { action: 'adjust'; input: AdjustInput }
  | { action: 'transfer'; input: TransferInput }
  | { action: 'level'; input: LevelInput };

export function runStockAction(partId: string, { action, input }: StockAction) {
  return apiRequest<PartDetail>(e.partAction(partId, action), { method: 'POST', body: input });
}

// --- Stock e movimentos ------------------------------------------------------------

export function listLevels(params: { workshop?: string; low?: boolean; search?: string } = {}, signal?: AbortSignal) {
  return apiRequest<Paginated<StockLevel>>(e.levels, { query: { page_size: 100, ...params }, signal });
}

export interface MovementListParams {
  part?: string;
  workshop?: string;
  type?: string;
}

export function listMovements(params: MovementListParams = {}, signal?: AbortSignal) {
  return apiRequest<Paginated<StockMovement>>(e.movements, { query: { page_size: 50, ...params }, signal });
}

export function reverseMovement(id: string, reason: string) {
  return apiRequest<StockMovement>(e.reverse(id), { method: 'POST', body: { reason } });
}

// --- Contagens -----------------------------------------------------------------------

export function listCounts(signal?: AbortSignal) {
  return apiRequest<Paginated<StockCount>>(e.counts, { query: { page_size: 50 }, signal });
}

export function getCount(id: string, signal?: AbortSignal) {
  return apiRequest<StockCountDetail>(e.count(id), { signal });
}

export function openCount(input: { workshop: string; notes?: string }) {
  return apiRequest<StockCountDetail>(e.counts, { method: 'POST', body: input });
}

export function recordCount(id: string, lines: { part: string; counted_quantity: string | null }[]) {
  return apiRequest<StockCountDetail>(e.countAction(id, 'record'), { method: 'POST', body: { lines } });
}

export function closeCount(id: string) {
  return apiRequest<StockCountDetail>(e.countAction(id, 'close'), { method: 'POST', body: {} });
}

// --- Ferramentas ---------------------------------------------------------------------

export function listTools(params: { workshop?: string; condition?: string } = {}, signal?: AbortSignal) {
  return apiRequest<Paginated<Tool>>(e.tools, { query: { page_size: 100, ...params }, signal });
}

export function saveTool(id: string | undefined, input: ToolInput) {
  return id
    ? apiRequest<Tool>(e.tool(id), { method: 'PATCH', body: input })
    : apiRequest<Tool>(e.tools, { method: 'POST', body: input });
}
