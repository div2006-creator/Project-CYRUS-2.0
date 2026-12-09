import { api } from './api';
import type { TimelineEvent } from '@/types/forensics';

export const timelineService = {
  async listByCase(
    caseId: string,
    params?: { evidence_id?: string; include_ambiguous?: boolean; limit?: number },
    signal?: AbortSignal
  ): Promise<TimelineEvent[]> {
    const { data } = await api.get<TimelineEvent[]>(`/cases/${caseId}/timeline`, {
      params,
      signal,
    });
    return data;
  },
};
