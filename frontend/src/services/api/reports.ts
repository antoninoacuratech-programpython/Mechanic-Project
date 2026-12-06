import type {
  AuditLogEntry,
  Compensation,
  FinancialReport,
  InventoryReport,
  OrdersReport,
  Paginated,
  Payroll,
  ProductivityRow,
  StaffMember,
} from '@/types/api';

import { apiRequest } from './client';
import { endpoints } from './endpoints';

export interface Period {
  from: string;
  to: string;
}

export interface ReportData {
  financial: FinancialReport;
  orders: OrdersReport;
  productivity: ProductivityRow[];
  inventory: InventoryReport;
}

export function getReport<K extends keyof ReportData>(kind: K, period: Period, signal?: AbortSignal) {
  return apiRequest<ReportData[K]>(endpoints.reports.report(kind), { query: { ...period }, signal });
}

export interface AuditFilters {
  action?: string;
  search?: string;
  from?: string;
  to?: string;
  page?: number;
}

export function listAuditLogs(params: AuditFilters, signal?: AbortSignal) {
  return apiRequest<Paginated<AuditLogEntry>>(endpoints.reports.audit, { query: { page_size: 50, ...params }, signal });
}

export function listAuditActions(signal?: AbortSignal) {
  return apiRequest<string[]>(endpoints.reports.auditActions, { signal });
}

export function listStaff(signal?: AbortSignal) {
  return apiRequest<StaffMember[]>(endpoints.hr.staff, { signal });
}

export function listCompensations(params: { user?: string; mechanic?: string }, signal?: AbortSignal) {
  return apiRequest<Paginated<Compensation>>(endpoints.hr.compensations, { query: { page_size: 100, ...params }, signal });
}

export interface CompensationInput {
  user?: string;
  mechanic?: string;
  base_salary: string;
  commission_rate: string;
  valid_from: string;
  notes?: string;
}

export function addCompensation(input: CompensationInput) {
  return apiRequest<Compensation>(endpoints.hr.compensations, { method: 'POST', body: input });
}

export function getPayroll(month: string, signal?: AbortSignal) {
  return apiRequest<Payroll>(endpoints.hr.payroll, { query: { month }, signal });
}
