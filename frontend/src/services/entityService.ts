import { api } from './api';
import type { EntityDetail, EntitySummary } from '@/types/forensics';

export const entityService = {
  async listByCase(
    caseId: string,
    params?: { entity_type?: string; q?: string },
    signal?: AbortSignal
  ): Promise<EntitySummary[]> {
    const { data } = await api.get<EntitySummary[]>(`/cases/${caseId}/entities`, {
      params,
      signal,
    });
    return data;
  },

  async getDetail(entityId: string, signal?: AbortSignal): Promise<EntityDetail> {
    const { data } = await api.get<EntityDetail>(`/entities/${entityId}`, { signal });
    return data;
  },
};
