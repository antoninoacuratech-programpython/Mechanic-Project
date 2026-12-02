import type { MileageReading, Paginated, Vehicle, VehicleDetail, VehicleInput } from '@/types/api';

import { apiRequest } from './client';
import { endpoints } from './endpoints';

export interface VehicleListParams {
  search?: string;
  customer?: string;
  is_active?: boolean;
  page_size?: number;
}

export function listVehicles(params: VehicleListParams = {}, signal?: AbortSignal) {
  return apiRequest<Paginated<Vehicle>>(endpoints.vehicles.list, {
    query: { page_size: 50, ...params },
    signal,
  });
}

export function getVehicle(id: string, signal?: AbortSignal) {
  return apiRequest<VehicleDetail>(endpoints.vehicles.detail(id), { signal });
}

export function createVehicle(input: VehicleInput) {
  return apiRequest<Vehicle>(endpoints.vehicles.list, { method: 'POST', body: input });
}

export function updateVehicle(id: string, input: VehicleInput) {
  return apiRequest<Vehicle>(endpoints.vehicles.detail(id), { method: 'PATCH', body: input });
}

export function transferVehicle(id: string, customer: string) {
  return apiRequest<VehicleDetail>(endpoints.vehicles.transfer(id), {
    method: 'POST',
    body: { customer },
  });
}

export function listMileage(id: string, signal?: AbortSignal) {
  return apiRequest<MileageReading[]>(endpoints.vehicles.mileage(id), { signal });
}

export function recordMileage(id: string, value: number, override_reason?: string) {
  return apiRequest<MileageReading>(endpoints.vehicles.mileage(id), {
    method: 'POST',
    body: { value, override_reason },
  });
}

export function setVehicleActive(id: string, active: boolean) {
  return apiRequest<Vehicle>(
    active ? endpoints.vehicles.activate(id) : endpoints.vehicles.deactivate(id),
    { method: 'POST' },
  );
}
