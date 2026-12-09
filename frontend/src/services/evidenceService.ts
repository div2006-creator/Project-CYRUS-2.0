import { api, API_BASE_URL } from './api';
import type {
  EvidenceDetail,
  EvidenceItem,
  EvidenceProcessingRun,
  ExtractedArtifact,
  IntegrityVerificationResult,
  ProcessingResult,
} from '@/types/forensics';

export const evidenceService = {
  async listByCase(caseId: string, signal?: AbortSignal): Promise<EvidenceItem[]> {
    const { data } = await api.get<EvidenceItem[]>(`/cases/${caseId}/evidence`, { signal });
    return data;
  },

  async getDetail(evidenceId: string, signal?: AbortSignal): Promise<EvidenceDetail> {
    const { data } = await api.get<EvidenceDetail>(`/evidence/${evidenceId}`, { signal });
    return data;
  },

  async getHistory(evidenceId: string, signal?: AbortSignal): Promise<EvidenceProcessingRun[]> {
    const { data } = await api.get<EvidenceProcessingRun[]>(`/evidence/${evidenceId}/history`, {
      signal,
    });
    return data;
  },

  async getArtifacts(
    evidenceId: string,
    artifactType?: string,
    signal?: AbortSignal
  ): Promise<ExtractedArtifact[]> {
    const { data } = await api.get<ExtractedArtifact[]>(`/evidence/${evidenceId}/artifacts`, {
      params: artifactType ? { artifact_type: artifactType } : undefined,
      signal,
    });
    return data;
  },

  async upload(
    caseId: string,
    file: File,
    options?: {
      uploadedBy?: string;
      notes?: string;
      onProgress?: (percent: number) => void;
    }
  ): Promise<EvidenceItem> {
    const formData = new FormData();
    formData.append('file', file);
    if (options?.uploadedBy) formData.append('uploaded_by', options.uploadedBy);
    if (options?.notes) formData.append('notes', options.notes);

    const { data } = await api.post<EvidenceItem>(`/cases/${caseId}/evidence`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
      timeout: 120000,
      onUploadProgress: (evt) => {
        if (options?.onProgress && evt.total) {
          options.onProgress(Math.round((evt.loaded * 100) / evt.total));
        }
      },
    });
    return data;
  },

  async verifyIntegrity(evidenceId: string, actor = 'investigator'): Promise<IntegrityVerificationResult> {
    const { data } = await api.post<IntegrityVerificationResult>(
      `/evidence/${evidenceId}/verify-integrity`,
      null,
      { params: { actor } }
    );
    return data;
  },

  async processOne(evidenceId: string, actor = 'investigator'): Promise<ProcessingResult> {
    const { data } = await api.post<ProcessingResult>(`/evidence/${evidenceId}/process`, null, {
      params: { actor },
      timeout: 120000,
    });
    return data;
  },

  async processAll(caseId: string, onlyPending = false, actor = 'investigator'): Promise<ProcessingResult[]> {
    const { data } = await api.post<ProcessingResult[]>(`/cases/${caseId}/process-all`, null, {
      params: { only_pending: onlyPending, actor },
      timeout: 180000,
    });
    return data;
  },

  getDownloadUrl(evidenceId: string): string {
    return `${API_BASE_URL}/api/v1/evidence/${evidenceId}/download`;
  },

  async downloadOriginal(evidenceId: string, filename: string): Promise<void> {
    const resp = await api.get<Blob>(`/evidence/${evidenceId}/download`, {
      responseType: 'blob',
    });
    const url = window.URL.createObjectURL(resp.data);
    const link = document.createElement('a');
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.URL.revokeObjectURL(url);
  },
};
