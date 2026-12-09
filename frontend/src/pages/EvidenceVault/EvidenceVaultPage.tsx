import { useRef, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  Download,
  Eye,
  FileUp,
  Play,
  PlayCircle,
  ShieldCheck,
  UploadCloud,
} from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import {
  EmptyState,
  ErrorBanner,
  LoadingState,
  PageHeader,
  SuccessBanner,
} from '@/components/common/StatusStates';
import { EvidenceDetailPanel } from '@/components/evidence/EvidenceDetailPanel';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table';
import { useInvestigation } from '@/hooks/useInvestigationContext';
import { extractApiErrorMessage } from '@/services/api';
import { evidenceService } from '@/services/evidenceService';
import type { IntegrityVerificationResult } from '@/types/forensics';
import { formatBytes, formatDateTime, truncateHash } from '@/utils/formatters';

const ALLOWED_EXTS = ['.pdf', '.txt', '.csv', '.json', '.png', '.jpg', '.jpeg', '.tiff', '.tif'];

export function EvidenceVaultPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const {
    selectedCaseId,
    selectedCase,
    selectedEvidenceId,
    setSelectedEvidenceId,
    pushNotification,
  } = useInvestigation();

  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [dragActive, setDragActive] = useState(false);
  const [uploadedBy, setUploadedBy] = useState('investigator');
  const [notes, setNotes] = useState('');
  const [uploadProgress, setUploadProgress] = useState<number | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);
  const [verifyBanner, setVerifyBanner] = useState<IntegrityVerificationResult | null>(null);

  const { data: evidenceList = [], isLoading } = useQuery({
    queryKey: ['case-evidence', selectedCaseId],
    queryFn: ({ signal }) => evidenceService.listByCase(selectedCaseId!, signal),
    enabled: Boolean(selectedCaseId),
  });

  const invalidateCaseQueries = () => {
    queryClient.invalidateQueries({ queryKey: ['case-evidence', selectedCaseId] });
    queryClient.invalidateQueries({ queryKey: ['case-detail', selectedCaseId] });
    queryClient.invalidateQueries({ queryKey: ['cases'] });
    queryClient.invalidateQueries({ queryKey: ['case-audit', selectedCaseId] });
  };

  const uploadMutation = useMutation({
    mutationFn: (file: File) =>
      evidenceService.upload(selectedCaseId!, file, {
        uploadedBy: uploadedBy.trim() || 'investigator',
        notes: notes.trim() || undefined,
        onProgress: (pct) => setUploadProgress(pct),
      }),
    onSuccess: (item) => {
      setUploadProgress(null);
      setErrorMsg(null);
      setNotes('');
      setSuccessMsg(
        `Registered ${item.evidence_number} (${item.original_filename}) with SHA-256 ${truncateHash(item.sha256_hash)}`
      );
      setSelectedEvidenceId(item.id);
      invalidateCaseQueries();
      pushNotification({
        title: 'Evidence Vaulted',
        detail: `${item.evidence_number} locked read-only (SHA-256 verified).`,
        tone: 'success',
      });
    },
    onError: (err) => {
      setUploadProgress(null);
      setSuccessMsg(null);
      setErrorMsg(extractApiErrorMessage(err));
    },
  });

  const verifyMutation = useMutation({
    mutationFn: (evidenceId: string) => evidenceService.verifyIntegrity(evidenceId),
    onSuccess: (res) => {
      setErrorMsg(null);
      setVerifyBanner(res);
      invalidateCaseQueries();
      queryClient.invalidateQueries({ queryKey: ['evidence-detail', res.evidence_id] });
      pushNotification({
        title: res.is_intact ? 'Integrity Verified' : 'Integrity Mismatch',
        detail: `${res.evidence_number}: ${res.integrity_status}`,
        tone: res.is_intact ? 'success' : 'error',
      });
    },
    onError: (err) => setErrorMsg(extractApiErrorMessage(err)),
  });

  const processOneMutation = useMutation({
    mutationFn: (evidenceId: string) => evidenceService.processOne(evidenceId),
    onSuccess: (res) => {
      setErrorMsg(null);
      setSuccessMsg(
        `Processed ${res.evidence_number}: ${res.artifacts_count} artifact(s), ${res.entities_mentions_count} entity mention(s), ${res.timeline_events_count} timeline event(s).`
      );
      invalidateCaseQueries();
      queryClient.invalidateQueries({ queryKey: ['evidence-detail', res.evidence_id] });
      queryClient.invalidateQueries({ queryKey: ['evidence-artifacts', res.evidence_id] });
      queryClient.invalidateQueries({ queryKey: ['case-entities', selectedCaseId] });
      queryClient.invalidateQueries({ queryKey: ['case-timeline', selectedCaseId] });
      pushNotification({
        title: 'Evidence Processed',
        detail: `${res.evidence_number} -> ${res.processing_status}`,
        tone: res.processing_status === 'COMPLETED' ? 'success' : 'warning',
      });
    },
    onError: (err) => setErrorMsg(extractApiErrorMessage(err)),
  });

  const processAllMutation = useMutation({
    mutationFn: () => evidenceService.processAll(selectedCaseId!, false),
    onSuccess: (results) => {
      setErrorMsg(null);
      const ok = results.filter((r) => r.processing_status === 'COMPLETED').length;
      setSuccessMsg(`Batch processed ${results.length} item(s): ${ok} completed.`);
      invalidateCaseQueries();
      queryClient.invalidateQueries({ queryKey: ['case-entities', selectedCaseId] });
      queryClient.invalidateQueries({ queryKey: ['case-timeline', selectedCaseId] });
      queryClient.invalidateQueries({ queryKey: ['case-graph', selectedCaseId] });
      pushNotification({
        title: 'Case Extraction Complete',
        detail: `${ok}/${results.length} evidence files processed.`,
        tone: 'success',
      });
    },
    onError: (err) => setErrorMsg(extractApiErrorMessage(err)),
  });

  const handleSelectedFiles = (files: FileList | null) => {
    if (!files || files.length === 0 || !selectedCaseId) return;
    const file = files[0];
    const dotIdx = file.name.lastIndexOf('.');
    const ext = dotIdx >= 0 ? file.name.slice(dotIdx).toLowerCase() : '';
    if (!ALLOWED_EXTS.includes(ext)) {
      setErrorMsg(
        `Unsupported file type '${ext || 'unknown'}'. Allowed formats: PDF, TXT, CSV, JSON, PNG, JPG, JPEG, TIFF.`
      );
      return;
    }
    setVerifyBanner(null);
    uploadMutation.mutate(file);
  };

  if (!selectedCaseId || !selectedCase) {
    return (
      <div className="space-y-6">
        <PageHeader title="Evidence Vault" subtitle="Immutable original evidence storage and SHA-256 verification." />
        <EmptyState
          title="Select an Investigation Case"
          description="Select or create a case before uploading digital evidence."
          action={<Button onClick={() => navigate('/investigations')}>Go to Investigations</Button>}
        />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title={`Evidence Vault — ${selectedCase.case_number}`}
        subtitle="Original uploaded files are stored read-only with streaming SHA-256 verification."
        actions={
          <Button
            onClick={() => processAllMutation.mutate()}
            disabled={evidenceList.length === 0 || processAllMutation.isPending}
          >
            <PlayCircle className="h-4 w-4" />
            {processAllMutation.isPending ? 'Processing Case...' : 'Process All Evidence'}
          </Button>
        }
      />

      {errorMsg && <ErrorBanner message={errorMsg} />}
      {successMsg && <SuccessBanner message={successMsg} />}

      {verifyBanner && (
        <div
          className={`rounded-xl border px-4 py-3 text-xs ${
            verifyBanner.is_intact
              ? 'border-emerald-200 bg-emerald-50 text-emerald-900'
              : 'border-red-200 bg-red-50 text-red-900'
          }`}
        >
          <div className="font-semibold">
            SHA-256 Verification ({verifyBanner.evidence_number}): {verifyBanner.integrity_status}
          </div>
          <div className="mt-1 font-mono text-[11px]">
            Expected: {verifyBanner.expected_sha256}
            <br />
            Computed: {verifyBanner.computed_sha256 || 'FILE MISSING'}
          </div>
        </div>
      )}

      {/* Upload Dropzone */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <FileUp className="h-4 w-4 text-blue-700" />
            Ingest Digital Evidence
          </CardTitle>
          <CardDescription>
            Supported formats: PDF, TXT, CSV, JSON, PNG, JPG, JPEG, TIFF (max 50 MB). Magic-byte validation enforced server-side.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">Uploaded By</label>
              <Input
                value={uploadedBy}
                onChange={(e) => setUploadedBy(e.target.value)}
                placeholder="Investigator name"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">
                Chain-of-Custody Notes (Optional)
              </label>
              <Input
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder="Seizure source, exhibit tag, or device ref"
              />
            </div>
          </div>

          <div
            role="button"
            tabIndex={0}
            onClick={() => fileInputRef.current?.click()}
            onKeyDown={(e) => {
              if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault();
                fileInputRef.current?.click();
              }
            }}
            onDragOver={(e) => {
              e.preventDefault();
              setDragActive(true);
            }}
            onDragLeave={() => setDragActive(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDragActive(false);
              handleSelectedFiles(e.dataTransfer.files);
            }}
            className={`flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed px-6 py-8 text-center transition-colors ${
              dragActive
                ? 'border-blue-600 bg-blue-50/70'
                : 'border-slate-300 bg-slate-50/60 hover:border-blue-400 hover:bg-slate-50'
            }`}
          >
            <UploadCloud className="mb-2 h-8 w-8 text-blue-700" />
            <div className="text-sm font-medium text-slate-800">
              Drag &amp; drop evidence file here, or click to browse
            </div>
            <div className="mt-1 text-xs text-slate-500">
              PDF, TXT, CSV, JSON, PNG, JPG, JPEG, TIFF • Original bytes preserved untouched
            </div>
            <input
              ref={fileInputRef}
              type="file"
              accept={ALLOWED_EXTS.join(',')}
              className="hidden"
              onChange={(e) => {
                handleSelectedFiles(e.target.files);
                e.target.value = '';
              }}
            />
          </div>

          {uploadProgress !== null && (
            <div className="space-y-1">
              <div className="flex justify-between text-xs text-slate-600">
                <span>Uploading and computing SHA-256...</span>
                <span className="font-mono">{uploadProgress}%</span>
              </div>
              <div className="h-2 w-full overflow-hidden rounded-full bg-slate-200">
                <div
                  className="h-full bg-blue-700 transition-all"
                  style={{ width: `${uploadProgress}%` }}
                />
              </div>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Evidence Registry Table */}
      <Card>
        <CardHeader>
          <CardTitle>Vaulted Evidence Registry ({evidenceList.length})</CardTitle>
          <CardDescription>
            Click any item to inspect SHA-256 hashes, extracted artifacts, metadata, and processing history.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {isLoading ? (
            <LoadingState label="Loading vaulted evidence..." />
          ) : evidenceList.length === 0 ? (
            <EmptyState
              title="No evidence files uploaded"
              description="Upload a PDF, CSV, JSON, TXT, or image file above to register it in the immutable vault."
            />
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Evidence ID</TableHead>
                  <TableHead>Filename &amp; Type</TableHead>
                  <TableHead>Size</TableHead>
                  <TableHead>SHA-256</TableHead>
                  <TableHead>Uploaded</TableHead>
                  <TableHead>Processing</TableHead>
                  <TableHead>Integrity</TableHead>
                  <TableHead className="text-right">Actions</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {evidenceList.map((ev) => (
                  <TableRow
                    key={ev.id}
                    className={ev.id === selectedEvidenceId ? 'bg-blue-50/50' : undefined}
                  >
                    <TableCell className="font-mono text-[11px] font-semibold text-blue-800">
                      {ev.evidence_number}
                    </TableCell>
                    <TableCell>
                      <div className="font-medium text-slate-900">{ev.original_filename}</div>
                      <div className="text-[11px] text-slate-500">
                        {ev.file_extension.toUpperCase()} • {ev.mime_type}
                      </div>
                    </TableCell>
                    <TableCell className="font-mono text-[11px]">
                      {formatBytes(ev.file_size_bytes)}
                    </TableCell>
                    <TableCell className="font-mono text-[11px]" title={ev.sha256_hash}>
                      {truncateHash(ev.sha256_hash, 10, 8)}
                    </TableCell>
                    <TableCell className="text-[11px] text-slate-500">
                      {formatDateTime(ev.uploaded_at)}
                    </TableCell>
                    <TableCell>
                      <Badge
                        variant={
                          ev.processing_status === 'COMPLETED'
                            ? 'emerald'
                            : ev.processing_status === 'FAILED'
                              ? 'red'
                              : 'neutral'
                        }
                      >
                        {ev.processing_status}
                      </Badge>
                    </TableCell>
                    <TableCell>
                      <Badge
                        variant={
                          ev.last_integrity_status.includes('VERIFIED') ? 'cyan' : 'red'
                        }
                      >
                        {ev.last_integrity_status}
                      </Badge>
                    </TableCell>
                    <TableCell className="text-right">
                      <div className="inline-flex items-center gap-1">
                        <Button
                          size="sm"
                          variant="ghost"
                          title="Inspect Evidence"
                          onClick={() => setSelectedEvidenceId(ev.id)}
                        >
                          <Eye className="h-3.5 w-3.5" />
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          title="Verify SHA-256 Integrity"
                          onClick={() => verifyMutation.mutate(ev.id)}
                        >
                          <ShieldCheck className="h-3.5 w-3.5 text-emerald-700" />
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          title="Process Evidence"
                          onClick={() => processOneMutation.mutate(ev.id)}
                        >
                          <Play className="h-3.5 w-3.5 text-blue-700" />
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          title="Download Original"
                          onClick={() =>
                            evidenceService.downloadOriginal(ev.id, ev.original_filename)
                          }
                        >
                          <Download className="h-3.5 w-3.5" />
                        </Button>
                      </div>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>

      {/* Evidence Detail Drawer/Card */}
      {selectedEvidenceId && (
        <EvidenceDetailPanel
          evidenceId={selectedEvidenceId}
          onClose={() => setSelectedEvidenceId(null)}
          onVerify={(id) => verifyMutation.mutate(id)}
          onProcess={(id) => processOneMutation.mutate(id)}
          isVerifying={verifyMutation.isPending}
          isProcessing={processOneMutation.isPending}
        />
      )}
    </div>
  );
}
