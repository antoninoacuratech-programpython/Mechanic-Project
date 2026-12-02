import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { companyKeys } from '@/features/company/queries';
import {
  createInvitation,
  getMemberWorkshops,
  listInvitations,
  listMembers,
  revokeInvitation,
  setMemberActive,
  setMemberWorkshops,
  updateMember,
} from '@/services/api/team';
import type { StaffRole } from '@/types/api';

export const teamKeys = {
  members: ['team', 'members'] as const,
  invitations: ['team', 'invitations'] as const,
  memberWorkshops: (id: string) => ['team', 'members', id, 'workshops'] as const,
};

export function useMembers() {
  return useQuery({ queryKey: teamKeys.members, queryFn: ({ signal }) => listMembers(signal) });
}

export function useInvitations(enabled: boolean) {
  return useQuery({
    queryKey: teamKeys.invitations,
    queryFn: ({ signal }) => listInvitations(signal),
    enabled,
  });
}

export function useMemberWorkshops(id: string | null) {
  return useQuery({
    queryKey: teamKeys.memberWorkshops(id ?? ''),
    queryFn: ({ signal }) => getMemberWorkshops(id!, signal),
    enabled: Boolean(id),
  });
}

function useInvalidateTeam() {
  const client = useQueryClient();
  return () => {
    void client.invalidateQueries({ queryKey: ['team'] });
    void client.invalidateQueries({ queryKey: companyKeys.subscription });
  };
}

export function useUpdateMember() {
  const invalidate = useInvalidateTeam();
  return useMutation({
    mutationFn: ({ id, ...input }: { id: string; role?: StaffRole; all_workshops?: boolean }) =>
      updateMember(id, input),
    onSuccess: invalidate,
  });
}

export function useSetMemberActive() {
  const invalidate = useInvalidateTeam();
  return useMutation({
    mutationFn: ({ id, active }: { id: string; active: boolean }) => setMemberActive(id, active),
    onSuccess: invalidate,
  });
}

export function useSetMemberWorkshops() {
  const invalidate = useInvalidateTeam();
  return useMutation({
    mutationFn: ({ id, workshopIds }: { id: string; workshopIds: string[] }) =>
      setMemberWorkshops(id, workshopIds),
    onSuccess: invalidate,
  });
}

export function useCreateInvitation() {
  const invalidate = useInvalidateTeam();
  return useMutation({ mutationFn: createInvitation, onSuccess: invalidate });
}

export function useRevokeInvitation() {
  const invalidate = useInvalidateTeam();
  return useMutation({ mutationFn: revokeInvitation, onSuccess: invalidate });
}
