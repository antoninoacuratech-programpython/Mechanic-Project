import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import {
  addCompensation,
  type AuditFilters,
  type CompensationInput,
  getPayroll,
  getReport,
  listAuditActions,
  listAuditLogs,
  listCompensations,
  listStaff,
  type Period,
  type ReportData,
} from '@/services/api/reports';

export function useReport<K extends keyof ReportData>(kind: K, period: Period, enabled = true) {
  return useQuery({ queryKey: ['reports', kind, period], queryFn: ({ signal }) => getReport(kind, period, signal), enabled });
}

export function useAuditLogs(params: AuditFilters) {
  return useQuery({ queryKey: ['audit', params], queryFn: ({ signal }) => listAuditLogs(params, signal), placeholderData: keepPreviousData });
}

export function useAuditActions() {
  return useQuery({ queryKey: ['audit', 'actions'], queryFn: ({ signal }) => listAuditActions(signal), staleTime: 60_000 });
}

export function useStaff() {
  return useQuery({ queryKey: ['hr', 'staff'], queryFn: ({ signal }) => listStaff(signal) });
}

export function useCompensations(params: { user?: string; mechanic?: string }, enabled = true) {
  return useQuery({ queryKey: ['hr', 'history', params], queryFn: ({ signal }) => listCompensations(params, signal), enabled });
}

export function usePayroll(month: string) {
  return useQuery({ queryKey: ['hr', 'payroll', month], queryFn: ({ signal }) => getPayroll(month, signal) });
}

export function useAddCompensation() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (input: CompensationInput) => addCompensation(input),
    onSuccess: () => void client.invalidateQueries({ queryKey: ['hr'] }),
  });
}
