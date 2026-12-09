import { api } from './api';
import type { AnomalyFinding, AnomalyThresholds } from '@/types/forensics';

export const anomalyService = {
  async analyze(
    caseId: string,
    thresholds?: AnomalyThresholds,
    actor = 'investigator'
  ): Promise<AnomalyFinding[]> {
    const { data } = await api.post<AnomalyFinding[]>(
      `/cases/${caseId}/analyze-anomalies`,
      thresholds ?? null,
      { params: { actor } }
    );
    return data;
  },

  async listByCase(
    caseId: string,
    params?: { category?: string; severity?: string },
    signal?: AbortSignal
  ): Promise<AnomalyFinding[]> {
    const { data } = await api.get<AnomalyFinding[]>(`/cases/${caseId}/anomalies`, {
      params,
      signal,
    });
    return data;
  },

  async getDetail(anomalyId: string, signal?: AbortSignal): Promise<AnomalyFinding> {
    const { data } = await api.get<AnomalyFinding>(`/anomalies/${anomalyId}`, { signal });
    return data;
  },
};
