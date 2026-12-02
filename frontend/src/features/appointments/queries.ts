import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import {
  type AppointmentListParams,
  createAppointment,
  listAppointments,
  transitionAppointment,
  updateAppointment,
} from '@/services/api/appointments';
import type { AppointmentInput, AppointmentStatus } from '@/types/api';

export const appointmentKeys = {
  all: ['appointments'] as const,
  list: (params: AppointmentListParams) => ['appointments', 'list', params] as const,
};

export function useAppointments(params: AppointmentListParams) {
  return useQuery({
    queryKey: appointmentKeys.list(params),
    queryFn: ({ signal }) => listAppointments(params, signal),
    // Ao mudar de semana mantém a anterior visível até chegar a nova.
    placeholderData: keepPreviousData,
  });
}

function useInvalidate() {
  const client = useQueryClient();
  return () => void client.invalidateQueries({ queryKey: appointmentKeys.all });
}

export function useSaveAppointment() {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: ({ id, input }: { id?: string; input: AppointmentInput }) =>
      id ? updateAppointment(id, input) : createAppointment(input),
    onSuccess: invalidate,
  });
}

export function useTransitionAppointment() {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: ({ id, to, reason }: { id: string; to: AppointmentStatus; reason?: string }) =>
      transitionAppointment(id, to, reason),
    onSuccess: invalidate,
  });
}
