import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { createMember, listMembers, setMemberActive, updateMember } from '@/services/api/team';
import type { Role, TeamMemberUpdateInput } from '@/types/api';

export const teamKeys = {
  all: ['team'] as const,
  members: (role?: Role) => ['team', 'members', role ?? 'all'] as const,
};

export function useMembers(role?: Role) {
  return useQuery({
    queryKey: teamKeys.members(role),
    queryFn: ({ signal }) => listMembers(role, signal),
  });
}

function useInvalidateTeam() {
  const client = useQueryClient();
  return () => {
    void client.invalidateQueries({ queryKey: teamKeys.all });
    // Um mecânico novo aparece como candidato a ficha de mecânico.
    void client.invalidateQueries({ queryKey: ['mechanics'] });
  };
}

export function useCreateMember() {
  const invalidate = useInvalidateTeam();
  return useMutation({ mutationFn: createMember, onSuccess: invalidate });
}

export function useUpdateMember() {
  const invalidate = useInvalidateTeam();
  return useMutation({
    mutationFn: ({ id, ...input }: { id: string } & TeamMemberUpdateInput) => updateMember(id, input),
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
