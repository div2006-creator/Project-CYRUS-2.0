import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Copy, Download, FileCode2, History, Play, ShieldCheck, X } from 'lucide-react';
import { LoadingState } from '@/components/common/StatusStates';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { evidenceService } from '@/services/evidenceService';
import { formatBytes, formatDateTime } from '@/utils/formatters';

interface EvidenceDetailPanelProps {
  evidenceId: string;
  onClose: () => void;
  onVerify: (evidenceId: string) => void;
  onProcess: (evidenceId: string) => void;
  isVerifying: boolean;
  isProcessing: boolean;
}

export function EvidenceDetailPanel({
  evidenceId,
  onClose,
  onVerify,
  onProcess,
  isVerifying,
  isProcessing,
}: EvidenceDetailPanelProps) {
  const [activeSubTab, setActiveSubTab] = useState<'metadata' | 'history' | 'artifacts'>('artifacts');
  const [copied, setCopied] = useState(false);

  const { data: detail, isLoading } = useQuery({
    queryKey: ['evidence-detail', evidenceId],
    queryFn: ({ signal }) => evidenceService.getDetail(evidenceId, signal),
  });

  const { data: artifacts = [], isLoading: artifactsLoading } = useQuery({
    queryKey: ['evidence-artifacts', evidenceId],
    queryFn: ({ signal }) => evidenceService.getArtifacts(evidenceId, undefined, signal),
  });

  if (isLoading || !detail) {
    return (
      <Card>
        <CardContent className="p-6">
          <LoadingState label="Loading evidence details..." />
        </CardContent>
      </Card>
    );
  }

  const copyHash = () => {
    navigator.clipboard.writeText(detail.sha256_hash);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };

  return (
    <Card className="border-blue-200">
      <CardHeader className="border-b border-slate-100 pb-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <div className="flex items-center gap-2">
              <span className="font-mono text-xs font-bold text-blue-800">
                {detail.evidence_number}
              </span>
              <Badge
                variant={
                  detail.last_integrity_status.includes('VERIFIED') ? 'emerald' : 'red'
                }
              >
                {detail.last_integrity_status}
              </Badge>
              <Badge variant={detail.processing_status === 'COMPLETED' ? 'blue' : 'neutral'}>
                {detail.processing_status}
              </Badge>
            </div>
            <CardTitle className="mt-1 text-base">{detail.original_filename}</CardTitle>
            <CardDescription>
              {detail.mime_type} • {formatBytes(detail.file_size_bytes)} • Uploaded by{' '}
              {detail.uploaded_by} at {formatDateTime(detail.uploaded_at)}
            </CardDescription>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Button
              size="sm"
              variant="outline"
              onClick={() => onVerify(detail.id)}
              disabled={isVerifying}
            >
              <ShieldCheck className="h-3.5 w-3.5 text-emerald-700" />
              {isVerifying ? 'Verifying...' : 'Verify SHA-256'}
            </Button>
            <Button
              size="sm"
              onClick={() => onProcess(detail.id)}
              disabled={isProcessing}
            >
              <Play className="h-3.5 w-3.5" />
              {isProcessing ? 'Processing...' : 'Process Evidence'}
            </Button>
            <Button
              size="sm"
              variant="secondary"
              onClick={() =>
                evidenceService.downloadOriginal(detail.id, detail.original_filename)
              }
            >
              <Download className="h-3.5 w-3.5" />
              Download Original
            </Button>
            <Button size="icon" variant="ghost" onClick={onClose} aria-label="Close detail">
              <X className="h-4 w-4" />
            </Button>
          </div>
        </div>

        {/* Full SHA-256 Bar */}
        <div className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2">
          <div className="min-w-0">
            <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">
              SHA-256 Cryptographic Digest (Immutable Vault)
            </span>
            <div className="break-all font-mono text-xs text-slate-900">{detail.sha256_hash}</div>
          </div>
          <Button size="sm" variant="ghost" onClick={copyHash}>
            <Copy className="h-3.5 w-3.5" />
            {copied ? 'Copied' : 'Copy'}
          </Button>
        </div>
      </CardHeader>

      <CardContent className="pt-4">
        <div className="mb-4 flex gap-2 border-b border-slate-200 pb-2 text-xs">
          <button
            type="button"
            onClick={() => setActiveSubTab('artifacts')}
            className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 font-medium ${
              activeSubTab === 'artifacts'
                ? 'bg-blue-50 text-blue-800'
                : 'text-slate-600 hover:bg-slate-100'
            }`}
          >
            <FileCode2 className="h-3.5 w-3.5" />
            Extracted Artifacts ({artifacts.length})
          </button>
          <button
            type="button"
            onClick={() => setActiveSubTab('history')}
            className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 font-medium ${
              activeSubTab === 'history'
                ? 'bg-blue-50 text-blue-800'
                : 'text-slate-600 hover:bg-slate-100'
            }`}
          >
            <History className="h-3.5 w-3.5" />
            Processing History ({detail.processing_runs.length})
          </button>
          <button
            type="button"
            onClick={() => setActiveSubTab('metadata')}
            className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 font-medium ${
              activeSubTab === 'metadata'
                ? 'bg-blue-50 text-blue-800'
                : 'text-slate-600 hover:bg-slate-100'
            }`}
          >
            Metadata &amp; Vault Info
          </button>
        </div>

        {activeSubTab === 'artifacts' && (
          <div className="max-h-96 space-y-2.5 overflow-y-auto pr-1">
            {artifactsLoading ? (
              <LoadingState label="Loading extracted artifacts..." />
            ) : artifacts.length === 0 ? (
              <p className="py-6 text-center text-xs text-slate-500">
                No artifacts extracted yet. Click &ldquo;Process Evidence&rdquo; above to parse this file.
              </p>
            ) : (
              artifacts.map((art) => (
                <div
                  key={art.id}
                  className="rounded-lg border border-slate-200 bg-slate-50/70 p-3 text-xs"
                >
                  <div className="mb-1.5 flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      <Badge variant="cyan">{art.artifact_type}</Badge>
                      <span className="font-mono font-semibold text-slate-800">
                        {art.page_or_row_ref}
                      </span>
                    </div>
                    {art.char_offset_start !== null && art.char_offset_end !== null && (
                      <span className="font-mono text-[10px] text-slate-400">
                        offsets {art.char_offset_start}–{art.char_offset_end}
                      </span>
                    )}
                  </div>
                  <pre className="whitespace-pre-wrap break-words font-mono text-[11px] leading-relaxed text-slate-700">
                    {art.raw_text || '(Empty text chunk)'}
                  </pre>
                </div>
              ))
            )}
          </div>
        )}

        {activeSubTab === 'history' && (
          <div className="space-y-2">
            {detail.processing_runs.map((run) => (
              <div
                key={run.id}
                className="flex flex-wrap items-start justify-between gap-2 rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs"
              >
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono font-semibold text-slate-900">{run.stage}</span>
                    <Badge variant={run.status === 'SUCCEEDED' ? 'emerald' : 'red'}>
                      {run.status}
                    </Badge>
                  </div>
                  {run.error_message && (
                    <p className="mt-1 text-red-700">{run.error_message}</p>
                  )}
                  <p className="mt-1 text-[11px] text-slate-500">
                    Records extracted: {run.records_extracted} • Duration: {run.duration_ms} ms
                  </p>
                </div>
                <span className="font-mono text-[11px] text-slate-400">
                  {formatDateTime(run.started_at)}
                </span>
              </div>
            ))}
          </div>
        )}

        {activeSubTab === 'metadata' && (
          <div className="space-y-3 text-xs">
            <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
              <div className="font-semibold text-slate-800">Notes</div>
              <p className="mt-1 text-slate-600">{detail.notes || 'None'}</p>
            </div>
            <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
              <div className="font-semibold text-slate-800">Vault Storage &amp; Parser Metadata</div>
              <pre className="mt-2 overflow-x-auto font-mono text-[11px] text-slate-700">
                {JSON.stringify(detail.metadata_json, null, 2)}
              </pre>
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
