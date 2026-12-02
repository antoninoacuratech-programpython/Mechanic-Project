import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import {
  addAbsence,
  createMechanic,
  createSpecialty,
  getSchedule,
  listAbsences,
  listCandidates,
  listMechanics,
  listSpecialties,
  type MechanicListParams,
  removeAbsence,
  setMechanicActive,
  setSchedule,
  updateMechanic,
  updateSpecialty,
} from '@/services/api/mechanics';
import type { MechanicInput, ScheduleSlot } from '@/types/api';

export const mechanicKeys = {
  all: ['mechanics'] as const,
  list: (params: MechanicListParams) => ['mechanics', 'list', params] as const,
  candidates: ['mechanics', 'candidates'] as const,
  schedule: (id: string) => ['mechanics', 'schedule', id] as const,
  absences: (id: string) => ['mechanics', 'absences', id] as const,
  specialties: ['specialties'] as const,
};

export function useMechanics(params: MechanicListParams) {
  return useQuery({
    queryKey: mechanicKeys.list(params),
    queryFn: ({ signal }) => listMechanics(params, signal),
  });
}

export function useCandidates(enabled: boolean) {
  return useQuery({
    queryKey: mechanicKeys.candidates,
    queryFn: ({ signal }) => listCandidates(signal),
    enabled,
  });
}

export function useSchedule(id: string) {
  return useQuery({ queryKey: mechanicKeys.schedule(id), queryFn: ({ signal }) => getSchedule(id, signal) });
}

export function useAbsences(id: string) {
  return useQuery({ queryKey: mechanicKeys.absences(id), queryFn: ({ signal }) => listAbsences(id, signal) });
}

export function useSpecialties() {
  return useQuery({
    queryKey: mechanicKeys.specialties,
    queryFn: ({ signal }) => listSpecialties(signal),
    staleTime: 5 * 60_000,
  });
}

function useInvalidate(...keys: readonly (readonly string[])[]) {
  const client = useQueryClient();
  return () => {
    for (const key of keys) void client.invalidateQueries({ queryKey: key });
  };
}

export function useSaveMechanic() {
  const invalidate = useInvalidate(mechanicKeys.all);
  return useMutation({
    mutationFn: ({ id, input }: { id?: string; input: MechanicInput }) =>
      id ? updateMechanic(id, input) : createMechanic(input),
    onSuccess: invalidate,
  });
}

export function useSetMechanicActive() {
  const invalidate = useInvalidate(mechanicKeys.all);
  return useMutation({
    mutationFn: ({ id, active }: { id: string; active: boolean }) => setMechanicActive(id, active),
    onSuccess: invalidate,
  });
}

export function useSaveSchedule() {
  const invalidate = useInvalidate(mechanicKeys.all);
  return useMutation({
    mutationFn: ({ id, slots }: { id: string; slots: ScheduleSlot[] }) => setSchedule(id, slots),
    onSuccess: invalidate,
  });
}

export function useAddAbsence() {
  const invalidate = useInvalidate(mechanicKeys.all);
  return useMutation({ mutationFn: addAbsence, onSuccess: invalidate });
}

export function useRemoveAbsence() {
  const invalidate = useInvalidate(mechanicKeys.all);
  return useMutation({ mutationFn: removeAbsence, onSuccess: invalidate });
}

export function useSaveSpecialty() {
  const invalidate = useInvalidate(mechanicKeys.specialties, mechanicKeys.all);
  return useMutation({
    mutationFn: ({ id, name, is_active }: { id?: string; name?: string; is_active?: boolean }) =>
      id ? updateSpecialty(id, { name, is_active }) : createSpecialty(name ?? ''),
    onSuccess: invalidate,
  });
}
