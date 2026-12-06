import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import {
  actOnPurchaseOrder,
  createPurchaseOrder,
  getPurchaseOrder,
  listPurchaseOrders,
  listSuppliers,
  type PurchaseAction,
  type PurchaseOrderInput,
  receiveGoods,
  type ReceiveInput,
  saveSupplier,
  updatePurchaseOrder,
} from '@/services/api/purchasing';
import type { SupplierInput } from '@/types/api';

/** Compras mexem em stock e pedidos de peças: invalida tudo o que depende disso. */
function useInvalidate() {
  const client = useQueryClient();
  return () => {
    for (const key of ['purchasing', 'inventory', 'part-requests']) void client.invalidateQueries({ queryKey: [key] });
  };
}

export function useSuppliers(params: { search?: string; is_active?: string } = {}) {
  return useQuery({ queryKey: ['purchasing', 'suppliers', params], queryFn: ({ signal }) => listSuppliers(params, signal) });
}

export function useSaveSupplier() {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: ({ id, input }: { id?: string; input: Partial<SupplierInput> }) => saveSupplier(id, input),
    onSuccess: invalidate,
  });
}

export function usePurchaseOrders(params: { status?: string; search?: string }) {
  return useQuery({ queryKey: ['purchasing', 'orders', params], queryFn: ({ signal }) => listPurchaseOrders(params, signal) });
}

export function usePurchaseOrder(id: string) {
  return useQuery({ queryKey: ['purchasing', 'order', id], queryFn: ({ signal }) => getPurchaseOrder(id, signal) });
}

export function useCreatePurchaseOrder() {
  const invalidate = useInvalidate();
  return useMutation({ mutationFn: (input: PurchaseOrderInput) => createPurchaseOrder(input), onSuccess: invalidate });
}

export function useUpdatePurchaseOrder() {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: ({ id, input }: { id: string; input: Partial<PurchaseOrderInput> }) => updatePurchaseOrder(id, input),
    onSuccess: invalidate,
  });
}

export function usePurchaseAction() {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: ({ id, ...action }: { id: string } & PurchaseAction) => actOnPurchaseOrder(id, action),
    onSuccess: invalidate,
  });
}

export function useReceiveGoods() {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: ({ id, input }: { id: string; input: ReceiveInput }) => receiveGoods(id, input),
    onSuccess: invalidate,
  });
}
