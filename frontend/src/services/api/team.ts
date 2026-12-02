import type {
  Paginated,
  Role,
  TeamMember,
  TeamMemberCreateInput,
  TeamMemberUpdateInput,
} from '@/types/api';

import { apiRequest } from './client';
import { endpoints } from './endpoints';

export function listMembers(role?: Role, signal?: AbortSignal) {
  return apiRequest<Paginated<TeamMember>>(endpoints.team.members, {
    query: { page_size: 100, ...(role ? { role } : {}) },
    signal,
  });
}

export function createMember(input: TeamMemberCreateInput) {
  return apiRequest<TeamMember>(endpoints.team.members, { method: 'POST', body: input });
}

export function updateMember(id: string, input: TeamMemberUpdateInput) {
  return apiRequest<TeamMember>(endpoints.team.member(id), { method: 'PATCH', body: input });
}

export function setMemberActive(id: string, active: boolean) {
  return apiRequest<TeamMember>(
    active ? endpoints.team.activate(id) : endpoints.team.deactivate(id),
    { method: 'POST' },
  );
}
