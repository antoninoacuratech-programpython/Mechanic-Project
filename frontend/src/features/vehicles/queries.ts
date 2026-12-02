import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import {
  createVehicle,
  getVehicle,
  listMileage,
  listVehicles,
  recordMileage,
  setVehicleActive,
  transferVehicle,
  updateVehicle,
  type VehicleListParams,
} from '@/services/api/vehicles';
import type { VehicleInput } from '@/types/api';

export const vehicleKeys = {
  all: ['vehicles'] as const,
  list: (params: VehicleListParams) => ['vehicles', 'list', params] as const,
  detail: (id: string) => ['vehicles', 'detail', id] as const,
  mileage: (id: string) => ['vehicles', 'mileage', id] as const,
};

export function useVehicles(params: VehicleListParams, enabled = true) {
  return useQuery({
    queryKey: vehicleKeys.list(params),
    queryFn: ({ signal }) => listVehicles(params, signal),
    enabled,
  });
}

export function useVehicle(id: string) {
  return useQuery({ queryKey: vehicleKeys.detail(id), queryFn: ({ signal }) => getVehicle(id, signal) });
}

export function useMileage(id: string) {
  return useQuery({ queryKey: vehicleKeys.mileage(id), queryFn: ({ signal }) => listMileage(id, signal) });
}

/** Veículos alteram contagens dos clientes: invalida ambos. */
function useInvalidate() {
  const client = useQueryClient();
  return () => {
    void client.invalidateQueries({ queryKey: vehicleKeys.all });
    void client.invalidateQueries({ queryKey: ['customers'] });
  };
}

export function useSaveVehicle() {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: ({ id, input }: { id?: string; input: VehicleInput }) =>
      id ? updateVehicle(id, input) : createVehicle(input),
    onSuccess: invalidate,
  });
}

export function useTransferVehicle() {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: ({ id, customer }: { id: string; customer: string }) => transferVehicle(id, customer),
    onSuccess: invalidate,
  });
}

export function useRecordMileage() {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: ({ id, value, reason }: { id: string; value: number; reason?: string }) =>
      recordMileage(id, value, reason),
    onSuccess: invalidate,
  });
}

export function useSetVehicleActive() {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: ({ id, active }: { id: string; active: boolean }) => setVehicleActive(id, active),
    onSuccess: invalidate,
  });
}
