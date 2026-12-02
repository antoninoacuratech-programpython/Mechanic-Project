import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import {
  closeCount,
  createPartCategory,
  getCount,
  getPart,
  listCounts,
  listMovements,
  listPartCategories,
  listParts,
  listTools,
  type MovementListParams,
  openCount,
  type PartListParams,
  recordCount,
  reverseMovement,
  runStockAction,
  savePart,
  saveTool,
  type StockAction,
} from '@/services/api/inventory';
import type { PartInput, ToolInput } from '@/types/api';

export const invKeys = {
  categories: ['inventory', 'categories'] as const,
  parts: (params: PartListParams) => ['inventory', 'parts', params] as const,
  part: (id: string) => ['inventory', 'part', id] as const,
  movements: (params: MovementListParams) => ['inventory', 'movements', params] as const,
  counts: ['inventory', 'counts'] as const,
  count: (id: string) => ['inventory', 'count', id] as const,
  tools: (params: object) => ['inventory', 'tools', params] as const,
};

/** Qualquer movimento muda peças, movimentos e contagens: invalida tudo. */
function useInvalidateInventory() {
  const client = useQueryClient();
  return () => void client.invalidateQueries({ queryKey: ['inventory'] });
}

export function usePartCategories() {
  return useQuery({ queryKey: invKeys.categories, queryFn: ({ signal }) => listPartCategories(signal) });
}

export function useCreatePartCategory() {
  const invalidate = useInvalidateInventory();
  return useMutation({ mutationFn: createPartCategory, onSuccess: invalidate });
}

export function useParts(params: PartListParams) {
  return useQuery({ queryKey: invKeys.parts(params), queryFn: ({ signal }) => listParts(params, signal) });
}

export function usePart(id: string) {
  return useQuery({ queryKey: invKeys.part(id), queryFn: ({ signal }) => getPart(id, signal) });
}

export function useSavePart() {
  const invalidate = useInvalidateInventory();
  return useMutation({
    mutationFn: ({ id, input }: { id?: string; input: PartInput }) => savePart(id, input),
    onSuccess: invalidate,
  });
}

export function useStockAction(partId: string) {
  const invalidate = useInvalidateInventory();
  return useMutation({ mutationFn: (action: StockAction) => runStockAction(partId, action), onSuccess: invalidate });
}

/** Peças no stock mínimo ou abaixo dele (`parts/?low_stock=true`). */
export function useLowStock() {
  const params: PartListParams = { low_stock: true, is_active: true, page_size: 100 };
  return useQuery({ queryKey: invKeys.parts(params), queryFn: ({ signal }) => listParts(params, signal) });
}

export function useMovements(params: MovementListParams, enabled = true) {
  return useQuery({
    queryKey: invKeys.movements(params),
    queryFn: ({ signal }) => listMovements(params, signal),
    enabled,
  });
}

export function useReverseMovement() {
  const invalidate = useInvalidateInventory();
  return useMutation({
    mutationFn: ({ id, reason }: { id: string; reason: string }) => reverseMovement(id, reason),
    onSuccess: invalidate,
  });
}

export function useCounts() {
  return useQuery({ queryKey: invKeys.counts, queryFn: ({ signal }) => listCounts(signal) });
}

export function useCount(id: string) {
  return useQuery({ queryKey: invKeys.count(id), queryFn: ({ signal }) => getCount(id, signal) });
}

export function useOpenCount() {
  const invalidate = useInvalidateInventory();
  return useMutation({ mutationFn: openCount, onSuccess: invalidate });
}

export function useRecordCount(id: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (lines: { part: string; counted_quantity: string | null }[]) => recordCount(id, lines),
    onSuccess: (count) => client.setQueryData(invKeys.count(id), count),
  });
}

export function useCloseCount(id: string) {
  const invalidate = useInvalidateInventory();
  return useMutation({ mutationFn: () => closeCount(id), onSuccess: invalidate });
}

export function useTools(params: { condition?: string } = {}) {
  return useQuery({ queryKey: invKeys.tools(params), queryFn: ({ signal }) => listTools(params, signal) });
}

export function useSaveTool() {
  const invalidate = useInvalidateInventory();
  return useMutation({
    mutationFn: ({ id, input }: { id?: string; input: ToolInput }) => saveTool(id, input),
    onSuccess: invalidate,
  });
}
