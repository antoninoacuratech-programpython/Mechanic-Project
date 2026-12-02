import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import {
  type CatalogInput,
  createOrder,
  createOrderFromQuote,
  createQuote,
  createTask,
  decideQuote,
  type DecisionInput,
  deleteTask,
  getOrder,
  getQuote,
  listCatalog,
  listOrders,
  listServiceCategories,
  listQuotes,
  listTasks,
  moveOrderParts,
  type PartMoveInput,
  type OrderListParams,
  type QuoteListParams,
  reopenOrder,
  saveCatalogItem,
  saveServiceCategory,
  sendQuote,
  transitionOrder,
  updateOrder,
  updateQuote,
  workOnTask,
} from '@/services/api/serviceOrders';
import type { LineInput, OrderStatus, Priority } from '@/types/api';

export const soKeys = {
  catalog: (search: string) => ['catalog', search] as const,
  serviceCategories: ['catalog', 'categories'] as const,
  quotes: (params: QuoteListParams) => ['quotes', 'list', params] as const,
  quote: (id: string) => ['quotes', 'detail', id] as const,
  orders: (params: OrderListParams) => ['orders', 'list', params] as const,
  order: (id: string) => ['orders', 'detail', id] as const,
  myTasks: ['tasks', 'mine'] as const,
};

/** Orçamentos, OS, tarefas, diagnósticos, veículos e os contadores dos painéis mudam em conjunto. */
function useInvalidateAll() {
  const client = useQueryClient();
  return () => {
    for (const key of ['quotes', 'orders', 'tasks', 'diagnostics', 'vehicles', 'panel']) {
      void client.invalidateQueries({ queryKey: [key] });
    }
  };
}

export function useCatalog(search = '') {
  return useQuery({
    queryKey: soKeys.catalog(search),
    queryFn: ({ signal }) => listCatalog({ search: search || undefined }, signal),
  });
}

export function useServiceCategories() {
  return useQuery({
    queryKey: soKeys.serviceCategories,
    queryFn: ({ signal }) => listServiceCategories(signal),
  });
}

export function useSaveServiceCategory() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ id, name }: { id?: string; name: string }) => saveServiceCategory(id, name),
    // O nome da categoria aparece nos serviços do catálogo.
    onSuccess: () => void client.invalidateQueries({ queryKey: ['catalog'] }),
  });
}

export function useSaveCatalogItem() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ id, input }: { id?: string; input: CatalogInput }) => saveCatalogItem(id, input),
    onSuccess: () => void client.invalidateQueries({ queryKey: ['catalog'] }),
  });
}

export function useQuotes(params: QuoteListParams) {
  return useQuery({ queryKey: soKeys.quotes(params), queryFn: ({ signal }) => listQuotes(params, signal) });
}

export function useQuote(id: string) {
  return useQuery({ queryKey: soKeys.quote(id), queryFn: ({ signal }) => getQuote(id, signal) });
}

export function useCreateQuote() {
  const invalidate = useInvalidateAll();
  return useMutation({ mutationFn: createQuote, onSuccess: invalidate });
}

export function useUpdateQuote() {
  const invalidate = useInvalidateAll();
  return useMutation({
    mutationFn: ({ id, input }: { id: string; input: { valid_until?: string; notes?: string; items?: LineInput[] } }) =>
      updateQuote(id, input),
    onSuccess: invalidate,
  });
}

export function useSendQuote() {
  const invalidate = useInvalidateAll();
  return useMutation({ mutationFn: sendQuote, onSuccess: invalidate });
}

export function useDecideQuote() {
  const invalidate = useInvalidateAll();
  return useMutation({
    mutationFn: ({ id, input }: { id: string; input: DecisionInput }) => decideQuote(id, input),
    onSuccess: invalidate,
  });
}

export function useCreateOrderFromQuote() {
  const invalidate = useInvalidateAll();
  return useMutation({
    mutationFn: ({ id, mileage_in }: { id: string; mileage_in?: number }) => createOrderFromQuote(id, { mileage_in }),
    onSuccess: invalidate,
  });
}

export function useOrders(params: OrderListParams) {
  return useQuery({ queryKey: soKeys.orders(params), queryFn: ({ signal }) => listOrders(params, signal) });
}

export function useOrder(id: string) {
  return useQuery({ queryKey: soKeys.order(id), queryFn: ({ signal }) => getOrder(id, signal) });
}

export function useCreateOrder() {
  const invalidate = useInvalidateAll();
  return useMutation({ mutationFn: createOrder, onSuccess: invalidate });
}

export function useUpdateOrder() {
  const invalidate = useInvalidateAll();
  return useMutation({
    mutationFn: ({ id, input }: { id: string; input: Parameters<typeof updateOrder>[1] }) => updateOrder(id, input),
    onSuccess: invalidate,
  });
}

export function useTransitionOrder() {
  const invalidate = useInvalidateAll();
  return useMutation({
    mutationFn: ({ id, to, reason, mileage_out }: { id: string; to: OrderStatus; reason?: string; mileage_out?: number }) =>
      transitionOrder(id, { to, reason, mileage_out }),
    onSuccess: invalidate,
  });
}

/** Peças da OS mudam também o inventário. */
export function useMoveOrderParts() {
  const client = useQueryClient();
  const invalidate = useInvalidateAll();
  return useMutation({
    mutationFn: ({ id, action, input }: { id: string; action: 'issue-parts' | 'return-parts'; input: PartMoveInput }) =>
      moveOrderParts(id, action, input),
    onSuccess: () => {
      invalidate();
      void client.invalidateQueries({ queryKey: ['inventory'] });
    },
  });
}

export function useReopenOrder() {
  const invalidate = useInvalidateAll();
  return useMutation({
    mutationFn: ({ id, reason }: { id: string; reason: string }) => reopenOrder(id, reason),
    onSuccess: invalidate,
  });
}

export function useMyTasks(enabled: boolean) {
  return useQuery({
    queryKey: soKeys.myTasks,
    queryFn: ({ signal }) => listTasks({ status: 'PENDENTE,EM_CURSO,PAUSADA' }, signal),
    enabled,
  });
}

export function useCreateTask() {
  const invalidate = useInvalidateAll();
  return useMutation({ mutationFn: createTask, onSuccess: invalidate });
}

export function useDeleteTask() {
  const invalidate = useInvalidateAll();
  return useMutation({ mutationFn: deleteTask, onSuccess: invalidate });
}

export function useWorkOnTask() {
  const invalidate = useInvalidateAll();
  return useMutation({
    mutationFn: ({ id, action }: { id: string; action: 'start' | 'pause' | 'complete' }) => workOnTask(id, action),
    onSuccess: invalidate,
  });
}

export type { Priority };
