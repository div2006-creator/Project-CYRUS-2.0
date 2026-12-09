import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { EvidenceDetailPanel } from '@/components/evidence/EvidenceDetailPanel';
import { evidenceService } from '@/services/evidenceService';

vi.mock('@/services/evidenceService', () => ({
  evidenceService: {
    getDetail: vi.fn(),
    getArtifacts: vi.fn(),
    downloadOriginal: vi.fn(),
  },
}));

const sampleDetail = {
  id: 'ev-111',
  case_id: 'case-111',
  evidence_number: 'EV-2026-0001',
  original_filename: 'fir_report.pdf',
  stored_path: 'storage/evidence_vault/case-111/fir_report.pdf',
  mime_type: 'application/pdf',
  file_extension: '.pdf',
  file_size_bytes: 3090,
  sha256_hash: 'd33cd6df9bef119d3aa623ce077de6cb67d6ad65acfa4d011a5a374e39e9db9b',
  uploaded_by: 'cyrus_demo_seeder',
  notes: 'SYNTHETIC DEMO ARTIFACT',
  uploaded_at: '2026-04-07T05:00:00Z',
  processing_status: 'COMPLETED',
  last_verified_at: '2026-04-07T05:01:00Z',
  last_integrity_status: 'VERIFIED',
  metadata_json: { page_count: 2 },
  processing_runs: [
    {
      id: 'run-1',
      evidence_id: 'ev-111',
      stage: 'FULL_INTELLIGENCE_PIPELINE',
      status: 'SUCCEEDED',
      records_extracted: 14,
      duration_ms: 82,
      details_json: {},
      error_message: null,
      started_at: '2026-04-07T05:01:00Z',
      completed_at: '2026-04-07T05:01:01Z',
    },
  ],
};

const sampleArtifacts = [
  {
    id: 'art-1',
    evidence_id: 'ev-111',
    artifact_type: 'PDF_PAGE',
    page_or_row_ref: 'page_1',
    raw_text: 'SYNTHETIC DEMONSTRATION DATA - Complainant: Ananya Verma',
    structured_data: null,
    char_offset_start: 0,
    char_offset_end: 58,
    created_at: '2026-04-07T05:01:00Z',
  },
];

describe('EvidenceDetailPanel', () => {
  it('displays SHA-256 digest, integrity badge, artifacts, history, and triggers callbacks', async () => {
    vi.mocked(evidenceService.getDetail).mockResolvedValueOnce(sampleDetail);
    vi.mocked(evidenceService.getArtifacts).mockResolvedValueOnce(sampleArtifacts);

    const onVerify = vi.fn();
    const onProcess = vi.fn();
    const onClose = vi.fn();
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const user = userEvent.setup();

    render(
      <QueryClientProvider client={client}>
        <EvidenceDetailPanel
          evidenceId="ev-111"
          onClose={onClose}
          onVerify={onVerify}
          onProcess={onProcess}
          isVerifying={false}
          isProcessing={false}
        />
      </QueryClientProvider>
    );

    await waitFor(() => {
      expect(screen.getByText('EV-2026-0001')).toBeInTheDocument();
    });

    expect(screen.getByText(sampleDetail.sha256_hash)).toBeInTheDocument();
    expect(screen.getByText('VERIFIED')).toBeInTheDocument();
    expect(screen.getByText(/Complainant: Ananya Verma/)).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /Verify SHA-256/i }));
    expect(onVerify).toHaveBeenCalledWith('ev-111');

    await user.click(screen.getByRole('button', { name: /Process Evidence/i }));
    expect(onProcess).toHaveBeenCalledWith('ev-111');

    await user.click(screen.getByRole('button', { name: /Processing History/i }));
    expect(screen.getByText('FULL_INTELLIGENCE_PIPELINE')).toBeInTheDocument();
    expect(screen.getByText('SUCCEEDED')).toBeInTheDocument();
  });
});
