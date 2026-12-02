import type {
  Diagnostic,
  DiagnosticCreateInput,
  DiagnosticDetail,
  DiagnosticPhoto,
  DiagnosticUpdateInput,
  Paginated,
} from '@/types/api';

import { apiRequest } from './client';
import { endpoints } from './endpoints';

export interface DiagnosticListParams {
  search?: string;
  status?: string;
  vehicle?: string;
  page_size?: number;
}

export function listDiagnostics(params: DiagnosticListParams = {}, signal?: AbortSignal) {
  return apiRequest<Paginated<Diagnostic>>(endpoints.diagnostics.list, {
    query: { page_size: 50, ...params },
    signal,
  });
}

export function getDiagnostic(id: string, signal?: AbortSignal) {
  return apiRequest<DiagnosticDetail>(endpoints.diagnostics.detail(id), { signal });
}

export function createDiagnostic(input: DiagnosticCreateInput) {
  return apiRequest<DiagnosticDetail>(endpoints.diagnostics.list, { method: 'POST', body: input });
}

export function updateDiagnostic(id: string, input: DiagnosticUpdateInput) {
  return apiRequest<DiagnosticDetail>(endpoints.diagnostics.detail(id), {
    method: 'PATCH',
    body: input,
  });
}

export function concludeDiagnostic(id: string) {
  return apiRequest<DiagnosticDetail>(endpoints.diagnostics.conclude(id), { method: 'POST' });
}

export function reopenDiagnostic(id: string) {
  return apiRequest<DiagnosticDetail>(endpoints.diagnostics.reopen(id), { method: 'POST' });
}

/** Web: `file` é um File do <input type="file">. */
export function uploadPhoto(id: string, file: Blob, name: string, caption = '') {
  const form = new FormData();
  form.append('file', file, name);
  form.append('caption', caption);
  return apiRequest<DiagnosticPhoto>(endpoints.diagnostics.photos(id), {
    method: 'POST',
    body: form,
    timeoutMs: 120_000,
  });
}

export function removePhoto(id: string) {
  return apiRequest<void>(endpoints.diagnostics.photo(id), { method: 'DELETE' });
}

/** Conteúdo protegido: pedido autenticado que devolve a imagem como Blob. */
export function getPhotoContent(id: string, signal?: AbortSignal) {
  return apiRequest<Blob>(endpoints.diagnostics.photoContent(id), { responseType: 'blob', signal });
}
