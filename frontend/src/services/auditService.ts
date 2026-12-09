import { api } from './api';
import type { AuditLogEntry } from '@/types/forensics';

export const auditService = {
  async listAll(
    params?: { case_id?: string; evidence_id?: string; limit?: number; offset?: number },
    signal?: AbortSignal
  ): Promise<AuditLogEntry[]> {
    const { data } = await api.get<AuditLogEntry[]>('/audit-logs', { params, signal });
    return data;
  },

  async listByCase(
    caseId: string,
    params?: { limit?: number; offset?: number },
    signal?: AbortSignal
  ): Promise<AuditLogEntry[]> {
    const { data } = await api.get<AuditLogEntry[]>(`/cases/${caseId}/audit-logs`, {
      params,
      signal,
    });
    return data;
  },
};
