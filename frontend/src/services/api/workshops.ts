import type { Paginated, Workshop, WorkshopInput } from '@/types/api';

import { apiRequest } from './client';
import { endpoints } from './endpoints';

export interface ListParams {
  search?: string;
  page?: number;
  page_size?: number;
}

export function listWorkshops(params: ListParams = {}, signal?: AbortSignal) {
  return apiRequest<Paginated<Workshop>>(endpoints.workshops.list, {
    query: { page_size: 100, ...params },
    signal,
  });
}

export function createWorkshop(input: WorkshopInput) {
  return apiRequest<Workshop>(endpoints.workshops.list, { method: 'POST', body: input });
}

export function updateWorkshop(id: string, input: Partial<WorkshopInput>) {
  return apiRequest<Workshop>(endpoints.workshops.detail(id), { method: 'PATCH', body: input });
}

export function setWorkshopActive(id: string, active: boolean) {
  return apiRequest<Workshop>(
    active ? endpoints.workshops.activate(id) : endpoints.workshops.deactivate(id),
    { method: 'POST' },
  );
}
