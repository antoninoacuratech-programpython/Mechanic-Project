import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import {
  type CatalogInput,
  createOrder,
  createOrderFromQuote,
  createQuote,
  createPartRequest,
  createTask,
  actOnPartRequest,
  listPartRequests,
  type PartRequestAction,
  decideDiscount,
  decideQuote,
  type DecisionInput,
  exceptionalStart,
  getQualityChecklist,
  submitQualityCheck,
  getDecisionProof,
  requestDiscountApproval,
  uploadDecisionProof,
  deleteTask,
  getOrder,
  getQuote,
  getReceptionPhotoContent,
  removeReceptionPhoto,
  uploadReceptionPhoto,
  validateReception,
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
import type { LineInput, OrderStatus, Priority, QualityCheckInput } from '@/types/api';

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

export function useRequestDiscount() {
  const invalidate = useInvalidateAll();
  return useMutation({
    mutationFn: ({ id, note }: { id: string; note?: string }) => requestDiscountApproval(id, note),
    onSuccess: invalidate,
  });
}

export function useDecideDiscount() {
  const invalidate = useInvalidateAll();
  return useMutation({
    mutationFn: ({ id, approve, note }: { id: string; approve: boolean; note?: string }) =>
      decideDiscount(id, { approve, note }),
    onSuccess: invalidate,
  });
}

export function useUploadDecisionProof(id: string) {
  const invalidate = useInvalidateAll();
  return useMutation({
    mutationFn: ({ file, name }: { file: Blob; name: string }) => uploadDecisionProof(id, file, name),
    onSuccess: invalidate,
  });
}

/** Abre o comprovativo numa nova janela (o ficheiro é protegido: vem como blob). */
export async function openDecisionProof(id: string) {
  const url = URL.createObjectURL(await getDecisionProof(id));
  window.open(url, '_blank', 'noopener');
  setTimeout(() => URL.revokeObjectURL(url), 60_000);
}

export function useQualityChecklist(enabled: boolean) {
  return useQuery({ queryKey: ['quality-checklist'], queryFn: ({ signal }) => getQualityChecklist(signal), enabled, staleTime: Infinity });
}

export function useQualityCheck() {
  const invalidate = useInvalidateAll();
  return useMutation({
    mutationFn: ({ id, input }: { id: string; input: QualityCheckInput }) => submitQualityCheck(id, input),
    onSuccess: invalidate,
  });
}

export function useExceptionalStart() {
  const invalidate = useInvalidateAll();
  return useMutation({
    mutationFn: ({ id, reason }: { id: string; reason: string }) => exceptionalStart(id, reason),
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

export function useValidateReception() {
  const invalidate = useInvalidateAll();
  return useMutation({ mutationFn: (id: string) => validateReception(id), onSuccess: invalidate });
}

export function useUploadReceptionPhoto(orderId: string) {
  const invalidate = useInvalidateAll();
  return useMutation({
    mutationFn: ({ file, name, caption }: { file: Blob; name: string; caption?: string }) =>
      uploadReceptionPhoto(orderId, file, name, caption),
    onSuccess: invalidate,
  });
}

export function useRemoveReceptionPhoto() {
  const invalidate = useInvalidateAll();
  return useMutation({ mutationFn: (id: string) => removeReceptionPhoto(id), onSuccess: invalidate });
}

/** URL local (object URL) de uma fotografia protegida da recepção. */
export function useReceptionPhotoUrl(id: string) {
  return useQuery({
    queryKey: ['reception-photo', id],
    queryFn: async ({ signal }) => URL.createObjectURL(await getReceptionPhotoContent(id, signal)),
    staleTime: Infinity,
    gcTime: 10 * 60_000,
  });
}

export function usePartRequests(params: { status?: string; service_order?: string }, enabled = true) {
  return useQuery({
    queryKey: ['part-requests', params],
    queryFn: ({ signal }) => listPartRequests(params, signal),
    enabled,
  });
}

export function useCreatePartRequest() {
  const invalidate = useInvalidateAll();
  return useMutation({ mutationFn: createPartRequest, onSuccess: invalidate });
}

export function usePartRequestAction() {
  const invalidate = useInvalidateAll();
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ id, ...action }: { id: string } & PartRequestAction) => actOnPartRequest(id, action),
    onSuccess: () => {
      invalidate();
      void client.invalidateQueries({ queryKey: ['part-requests'] });
      void client.invalidateQueries({ queryKey: ['inventory'] });
    },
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
