import type { Readiness } from '@/types/api';

import { apiRequest } from './client';
import { endpoints } from './endpoints';

/** Estado das dependências do backend. 503 é uma resposta válida (sistema degradado). */
export function getReadiness(signal?: AbortSignal): Promise<Readiness> {
  return apiRequest<Readiness>(endpoints.health.ready, { acceptStatuses: [503], signal });
}
