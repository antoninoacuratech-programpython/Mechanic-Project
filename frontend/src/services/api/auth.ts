import { CLIENT_TYPE } from '@/services/auth/refreshStorage';
import type { Session, TokenResponse } from '@/types/api';

import { apiRequest } from './client';
import { endpoints } from './endpoints';

/** Cabeçalho exigido pelo backend quando o refresh vem do cookie (protecção CSRF). */
const CSRF_HEADER = { 'X-Requested-With': 'SysMach' };

export function login(email: string, password: string): Promise<TokenResponse> {
  return apiRequest(endpoints.auth.login, {
    method: 'POST',
    body: { email, password, client: CLIENT_TYPE },
    skipAuth: true,
  });
}

/** Mobile envia o refresh guardado; Web usa o cookie HttpOnly. */
export function refresh(storedRefresh: string | null): Promise<TokenResponse> {
  return apiRequest(endpoints.auth.refresh, {
    method: 'POST',
    body: storedRefresh ? { refresh: storedRefresh } : {},
    headers: CSRF_HEADER,
    skipAuth: true,
  });
}

export function logout(storedRefresh: string | null): Promise<void> {
  return apiRequest(endpoints.auth.logout, {
    method: 'POST',
    body: storedRefresh ? { refresh: storedRefresh } : {},
    headers: CSRF_HEADER,
    skipAuth: true,
  });
}

export function getSession(): Promise<Session> {
  return apiRequest(endpoints.auth.me);
}

export function requestPasswordReset(email: string): Promise<void> {
  return apiRequest(endpoints.auth.passwordForgot, {
    method: 'POST',
    body: { email },
    skipAuth: true,
  });
}

export function resetPassword(uid: string, token: string, newPassword: string): Promise<void> {
  return apiRequest(endpoints.auth.passwordReset, {
    method: 'POST',
    body: { uid, token, new_password: newPassword },
    skipAuth: true,
  });
}

export function changePassword(currentPassword: string, newPassword: string): Promise<void> {
  return apiRequest(endpoints.auth.passwordChange, {
    method: 'POST',
    body: { current_password: currentPassword, new_password: newPassword },
  });
}
