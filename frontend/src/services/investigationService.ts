import { api } from './api';
import type {
  AiObservation,
  InvestigationRunResult,
  OllamaStatus,
} from '@/types/forensics';

export const investigationService = {
  async getOllamaStatus(signal?: AbortSignal): Promise<OllamaStatus> {
    const { data } = await api.get<OllamaStatus>('/ai/ollama-status', { signal });
    return data;
  },

  async investigate(
    caseId: string,
    payload: { use_ollama?: boolean; actor?: string } = { use_ollama: true }
  ): Promise<InvestigationRunResult> {
    const { data } = await api.post<InvestigationRunResult>(
      `/cases/${caseId}/investigate`,
      payload,
      { timeout: 60000 }
    );
    return data;
  },

  async ask(
    caseId: string,
    payload: { question: string; use_ollama?: boolean; actor?: string }
  ): Promise<AiObservation> {
    const { data } = await api.post<AiObservation>(`/cases/${caseId}/ask`, payload, {
      timeout: 60000,
    });
    return data;
  },

  async listObservations(
    caseId: string,
    params?: { classification?: string; topic?: string },
    signal?: AbortSignal
  ): Promise<AiObservation[]> {
    const { data } = await api.get<AiObservation[]>(`/cases/${caseId}/observations`, {
      params,
      signal,
    });
    return data;
  },
};
