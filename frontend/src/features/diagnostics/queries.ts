import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import {
  concludeDiagnostic,
  createDiagnostic,
  type DiagnosticListParams,
  getDiagnostic,
  getPhotoContent,
  listDiagnostics,
  removePhoto,
  reopenDiagnostic,
  updateDiagnostic,
  uploadPhoto,
} from '@/services/api/diagnostics';
import type { DiagnosticDetail, DiagnosticUpdateInput } from '@/types/api';

export const diagnosticKeys = {
  all: ['diagnostics'] as const,
  list: (params: DiagnosticListParams) => ['diagnostics', 'list', params] as const,
  detail: (id: string) => ['diagnostics', 'detail', id] as const,
  photo: (id: string) => ['diagnostics', 'photo', id] as const,
};

export function useDiagnostics(params: DiagnosticListParams) {
  return useQuery({
    queryKey: diagnosticKeys.list(params),
    queryFn: ({ signal }) => listDiagnostics(params, signal),
  });
}

export function useDiagnostic(id: string) {
  return useQuery({
    queryKey: diagnosticKeys.detail(id),
    queryFn: ({ signal }) => getDiagnostic(id, signal),
  });
}

/** URL local (object URL) de uma fotografia protegida; libertada pelo GC do browser ao recarregar. */
export function usePhotoUrl(id: string) {
  return useQuery({
    queryKey: diagnosticKeys.photo(id),
    queryFn: async ({ signal }) => URL.createObjectURL(await getPhotoContent(id, signal)),
    staleTime: Infinity,
    gcTime: 10 * 60_000,
  });
}

function useSetDetail() {
  const client = useQueryClient();
  return (detail: DiagnosticDetail) => {
    client.setQueryData(diagnosticKeys.detail(detail.id), detail);
    void client.invalidateQueries({ queryKey: ['diagnostics', 'list'] });
    // A abertura muda o agendamento e a quilometragem do veículo.
    void client.invalidateQueries({ queryKey: ['appointments'] });
    void client.invalidateQueries({ queryKey: ['vehicles'] });
  };
}

export function useCreateDiagnostic() {
  const setDetail = useSetDetail();
  return useMutation({ mutationFn: createDiagnostic, onSuccess: setDetail });
}

export function useUpdateDiagnostic() {
  const setDetail = useSetDetail();
  return useMutation({
    mutationFn: ({ id, input }: { id: string; input: DiagnosticUpdateInput }) =>
      updateDiagnostic(id, input),
    onSuccess: setDetail,
  });
}

export function useConcludeDiagnostic() {
  const setDetail = useSetDetail();
  return useMutation({ mutationFn: concludeDiagnostic, onSuccess: setDetail });
}

export function useReopenDiagnostic() {
  const setDetail = useSetDetail();
  return useMutation({ mutationFn: reopenDiagnostic, onSuccess: setDetail });
}

export function useUploadPhoto(diagnosticId: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ file, name, caption }: { file: Blob; name: string; caption?: string }) =>
      uploadPhoto(diagnosticId, file, name, caption),
    onSuccess: () => void client.invalidateQueries({ queryKey: diagnosticKeys.detail(diagnosticId) }),
  });
}

export function useRemovePhoto(diagnosticId: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: removePhoto,
    onSuccess: () => void client.invalidateQueries({ queryKey: diagnosticKeys.detail(diagnosticId) }),
  });
}
