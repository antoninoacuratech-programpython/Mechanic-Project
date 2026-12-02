import type { Oficina, OficinaInput, Panel, PanelKind } from '@/types/api';

import { apiRequest } from './client';
import { endpoints } from './endpoints';

export function getOficina(signal?: AbortSignal) {
  return apiRequest<Oficina>(endpoints.oficina, { signal });
}

export function updateOficina(input: OficinaInput) {
  return apiRequest<Oficina>(endpoints.oficina, { method: 'PATCH', body: input });
}

export function getPanel(panel: PanelKind, signal?: AbortSignal) {
  return apiRequest<Panel>(endpoints.panel(panel), { signal });
}
