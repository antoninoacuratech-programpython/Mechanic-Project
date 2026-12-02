import type { Appointment, AppointmentInput, AppointmentStatus, Paginated } from '@/types/api';

import { apiRequest } from './client';
import { endpoints } from './endpoints';

export interface AppointmentListParams {
  start_from?: string;
  start_to?: string;
  workshop?: string;
  mechanic?: string;
  status?: string;
}

export function listAppointments(params: AppointmentListParams, signal?: AbortSignal) {
  return apiRequest<Paginated<Appointment>>(endpoints.appointments.list, {
    query: { page_size: 500, ...params },
    signal,
  });
}

export function createAppointment(input: AppointmentInput) {
  return apiRequest<Appointment>(endpoints.appointments.list, { method: 'POST', body: input });
}

export function updateAppointment(id: string, input: AppointmentInput) {
  return apiRequest<Appointment>(endpoints.appointments.detail(id), { method: 'PATCH', body: input });
}

export function transitionAppointment(id: string, to: AppointmentStatus, reason = '') {
  return apiRequest<Appointment>(endpoints.appointments.transition(id), {
    method: 'POST',
    body: { to, reason },
  });
}
