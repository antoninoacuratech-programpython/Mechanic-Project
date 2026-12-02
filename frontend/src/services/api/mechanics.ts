import type {
  Absence,
  Mechanic,
  MechanicCandidate,
  MechanicInput,
  Paginated,
  ScheduleSlot,
  Specialty,
} from '@/types/api';

import { apiRequest } from './client';
import { endpoints } from './endpoints';

export interface MechanicListParams {
  search?: string;
  workshop?: string;
  specialty?: string;
  is_active?: boolean;
  page_size?: number;
}

export function listMechanics(params: MechanicListParams = {}, signal?: AbortSignal) {
  return apiRequest<Paginated<Mechanic>>(endpoints.mechanics.list, {
    query: { page_size: 50, ...params },
    signal,
  });
}

export function createMechanic(input: MechanicInput) {
  return apiRequest<Mechanic>(endpoints.mechanics.list, { method: 'POST', body: input });
}

export function updateMechanic(id: string, input: MechanicInput) {
  return apiRequest<Mechanic>(endpoints.mechanics.detail(id), { method: 'PATCH', body: input });
}

export function setMechanicActive(id: string, active: boolean) {
  return apiRequest<Mechanic>(
    active ? endpoints.mechanics.activate(id) : endpoints.mechanics.deactivate(id),
    { method: 'POST' },
  );
}

export function listCandidates(signal?: AbortSignal) {
  return apiRequest<MechanicCandidate[]>(endpoints.mechanics.candidates, { signal });
}

export function getSchedule(id: string, signal?: AbortSignal) {
  return apiRequest<ScheduleSlot[]>(endpoints.mechanics.schedule(id), { signal });
}

export function setSchedule(id: string, slots: ScheduleSlot[]) {
  return apiRequest<ScheduleSlot[]>(endpoints.mechanics.schedule(id), {
    method: 'PUT',
    body: { slots },
  });
}

export function listAbsences(mechanic: string, signal?: AbortSignal) {
  return apiRequest<Paginated<Absence>>(endpoints.mechanics.absences, {
    query: { mechanic, page_size: 50 },
    signal,
  });
}

export function addAbsence(input: { mechanic: string; start_at: string; end_at: string; reason?: string }) {
  return apiRequest<Absence>(endpoints.mechanics.absences, { method: 'POST', body: input });
}

export function removeAbsence(id: string) {
  return apiRequest<void>(endpoints.mechanics.absence(id), { method: 'DELETE' });
}

export function listSpecialties(signal?: AbortSignal) {
  return apiRequest<Paginated<Specialty>>(endpoints.mechanics.specialties, {
    query: { page_size: 100 },
    signal,
  });
}

export function createSpecialty(name: string) {
  return apiRequest<Specialty>(endpoints.mechanics.specialties, { method: 'POST', body: { name } });
}

export function updateSpecialty(id: string, input: { name?: string; is_active?: boolean }) {
  return apiRequest<Specialty>(endpoints.mechanics.specialty(id), { method: 'PATCH', body: input });
}
