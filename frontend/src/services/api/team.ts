import type {
  CreatedInvitation,
  Invitation,
  Paginated,
  StaffRole,
  TeamMember,
  Workshop,
} from '@/types/api';

import { apiRequest } from './client';
import { endpoints } from './endpoints';

export function listMembers(signal?: AbortSignal) {
  return apiRequest<Paginated<TeamMember>>(endpoints.team.members, {
    query: { page_size: 100 },
    signal,
  });
}

export function updateMember(id: string, input: { role?: StaffRole; all_workshops?: boolean }) {
  return apiRequest<TeamMember>(endpoints.team.member(id), { method: 'PATCH', body: input });
}

export function setMemberActive(id: string, active: boolean) {
  return apiRequest<TeamMember>(
    active ? endpoints.team.activate(id) : endpoints.team.deactivate(id),
    { method: 'POST' },
  );
}

export function getMemberWorkshops(id: string, signal?: AbortSignal) {
  return apiRequest<Workshop[]>(endpoints.team.memberWorkshops(id), { signal });
}

export function setMemberWorkshops(id: string, workshopIds: string[]) {
  return apiRequest<Workshop[]>(endpoints.team.memberWorkshops(id), {
    method: 'PUT',
    body: { workshops: workshopIds },
  });
}

export function listInvitations(signal?: AbortSignal) {
  return apiRequest<Paginated<Invitation>>(endpoints.team.invitations, {
    query: { page_size: 100, ordering: '-created_at' },
    signal,
  });
}

export function createInvitation(input: { email: string; role: StaffRole; all_workshops?: boolean }) {
  return apiRequest<CreatedInvitation>(endpoints.team.invitations, { method: 'POST', body: input });
}

export function revokeInvitation(id: string) {
  return apiRequest<Invitation>(endpoints.team.revokeInvitation(id), { method: 'POST' });
}
