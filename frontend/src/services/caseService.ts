import { api } from './api';
import type { CaseCreateInput, CaseDetail, CaseSummary } from '@/types/forensics';

export const caseService = {
  async list(signal?: AbortSignal): Promise<CaseSummary[]> {
    const { data } = await api.get<CaseSummary[]>('/cases', { signal });
    return data;
  },

  async getById(caseId: string, signal?: AbortSignal): Promise<CaseDetail> {
    const { data } = await api.get<CaseDetail>(`/cases/${caseId}`, { signal });
    return data;
  },

  async create(payload: CaseCreateInput): Promise<CaseSummary> {
    const { data } = await api.post<CaseSummary>('/cases', payload);
    return data;
  },
};
