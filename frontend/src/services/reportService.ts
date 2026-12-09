import { api } from './api';
import type { InvestigationReport, ReportCreateInput } from '@/types/forensics';

export const reportService = {
  async listByCase(caseId: string, signal?: AbortSignal): Promise<InvestigationReport[]> {
    const { data } = await api.get<InvestigationReport[]>(`/cases/${caseId}/reports`, { signal });
    return data;
  },

  async generate(caseId: string, payload: ReportCreateInput = {}): Promise<InvestigationReport> {
    const { data } = await api.post<InvestigationReport>(`/cases/${caseId}/reports`, payload, {
      timeout: 60000,
    });
    return data;
  },

  async downloadPdf(reportId: string, reportNumber: string): Promise<void> {
    const resp = await api.get<Blob>(`/reports/${reportId}/download`, {
      responseType: 'blob',
    });
    const url = window.URL.createObjectURL(resp.data);
    const link = document.createElement('a');
    link.href = url;
    link.download = `${reportNumber}.pdf`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.URL.revokeObjectURL(url);
  },
};
