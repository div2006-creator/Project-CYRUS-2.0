import { useState } from 'react';
import { zodResolver } from '@hookform/resolvers/zod';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { CheckCircle2, FolderKanban, FolderPlus, ArrowRight, HardDrive } from 'lucide-react';
import { useForm } from 'react-hook-form';
import { useNavigate } from 'react-router-dom';
import { z } from 'zod';
import {
  EmptyState,
  ErrorBanner,
  LoadingState,
  PageHeader,
  SuccessBanner,
} from '@/components/common/StatusStates';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Input, Textarea } from '@/components/ui/input';
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table';
import { useInvestigation } from '@/hooks/useInvestigationContext';
import { extractApiErrorMessage } from '@/services/api';
import { auditService } from '@/services/auditService';
import { caseService } from '@/services/caseService';
import { evidenceService } from '@/services/evidenceService';
import { formatBytes, formatDateTime } from '@/utils/formatters';

const createCaseSchema = z.object({
  title: z.string().min(3, 'Case title must be at least 3 characters.').max(255),
  lead_investigator: z
    .string()
    .min(2, 'Lead investigator name is required.')
    .max(128),
  case_number: z
    .string()
    .trim()
    .optional()
    .refine((v) => !v || /^[A-Za-z0-9_-]{3,64}$/.test(v), {
      message: 'Case number must be 3–64 alphanumeric, dash, or underscore characters.',
    }),
  description: z.string().max(4000).optional(),
});

type CreateCaseForm = z.infer<typeof createCaseSchema>;

export function InvestigationsPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const {
    cases,
    casesLoading,
    selectedCaseId,
    setSelectedCaseId,
    pushNotification,
  } = useInvestigation();

  const [createdMsg, setCreatedMsg] = useState<string | null>(null);
  const [submitError, setSubmitError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<CreateCaseForm>({
    resolver: zodResolver(createCaseSchema),
    defaultValues: {
      title: '',
      lead_investigator: '',
      case_number: '',
      description: '',
    },
  });

  const createMutation = useMutation({
    mutationFn: (payload: CreateCaseForm) =>
      caseService.create({
        title: payload.title,
        lead_investigator: payload.lead_investigator,
        case_number: payload.case_number?.trim() ? payload.case_number.trim() : undefined,
        description: payload.description?.trim() ? payload.description.trim() : undefined,
      }),
    onSuccess: (created) => {
      setSubmitError(null);
      setCreatedMsg(`Case ${created.case_number} created and selected.`);
      setSelectedCaseId(created.id);
      reset();
      queryClient.invalidateQueries({ queryKey: ['cases'] });
      pushNotification({
        title: 'Investigation Created',
        detail: `${created.case_number} — ${created.title}`,
        tone: 'success',
      });
    },
    onError: (err) => {
      setCreatedMsg(null);
      setSubmitError(extractApiErrorMessage(err));
    },
  });

  const { data: caseDetail } = useQuery({
    queryKey: ['case-detail', selectedCaseId],
    queryFn: ({ signal }) => caseService.getById(selectedCaseId!, signal),
    enabled: Boolean(selectedCaseId),
  });

  const { data: caseEvidence = [] } = useQuery({
    queryKey: ['case-evidence', selectedCaseId],
    queryFn: ({ signal }) => evidenceService.listByCase(selectedCaseId!, signal),
    enabled: Boolean(selectedCaseId),
  });

  const { data: caseLogs = [] } = useQuery({
    queryKey: ['case-audit', selectedCaseId],
    queryFn: ({ signal }) => auditService.listByCase(selectedCaseId!, { limit: 10 }, signal),
    enabled: Boolean(selectedCaseId),
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Investigations"
        subtitle="Create, select, and inspect digital forensics case files stored in PostgreSQL."
      />

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
        {/* Create New Case Form */}
        <Card className="xl:col-span-5">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <FolderPlus className="h-4 w-4 text-blue-700" />
              New Investigation Case
            </CardTitle>
            <CardDescription>
              Register a new case container. Case numbers auto-generate if omitted.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form
              onSubmit={handleSubmit((vals) => createMutation.mutate(vals))}
              className="space-y-3.5"
            >
              {createdMsg && <SuccessBanner message={createdMsg} />}
              {submitError && <ErrorBanner message={submitError} />}

              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Case Title *
                </label>
                <Input
                  {...register('title')}
                  placeholder="e.g., Synthetic UPI Cyber Fraud Case"
                />
                {errors.title && (
                  <p className="mt-1 text-[11px] text-red-600">{errors.title.message}</p>
                )}
              </div>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Lead Investigator *
                  </label>
                  <Input
                    {...register('lead_investigator')}
                    placeholder="e.g., DSP K. Nair"
                  />
                  {errors.lead_investigator && (
                    <p className="mt-1 text-[11px] text-red-600">
                      {errors.lead_investigator.message}
                    </p>
                  )}
                </div>

                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Custom Case Number (Optional)
                  </label>
                  <Input {...register('case_number')} placeholder="e.g., SBIC-2026-0101" />
                  {errors.case_number && (
                    <p className="mt-1 text-[11px] text-red-600">
                      {errors.case_number.message}
                    </p>
                  )}
                </div>
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Case Description &amp; Scope
                </label>
                <Textarea
                  {...register('description')}
                  placeholder="Scope, seized devices, or FIR reference..."
                />
                {errors.description && (
                  <p className="mt-1 text-[11px] text-red-600">
                    {errors.description.message}
                  </p>
                )}
              </div>

              <Button type="submit" disabled={createMutation.isPending} className="w-full">
                {createMutation.isPending ? 'Creating Investigation...' : 'Create Investigation Case'}
              </Button>
            </form>
          </CardContent>
        </Card>

        {/* Cases List */}
        <Card className="xl:col-span-7">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <FolderKanban className="h-4 w-4 text-blue-700" />
              Registered Cases ({cases.length})
            </CardTitle>
            <CardDescription>
              Select an investigation to activate its vault, entities, graph, and reports.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {casesLoading ? (
              <LoadingState label="Loading registered investigations..." />
            ) : cases.length === 0 ? (
              <EmptyState
                title="No cases registered yet"
                description="Use the form on the left to register your first digital forensics investigation."
              />
            ) : (
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Case #</TableHead>
                    <TableHead>Title &amp; Lead</TableHead>
                    <TableHead>Evidence</TableHead>
                    <TableHead>Status</TableHead>
                    <TableHead className="text-right">Action</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {cases.map((c) => {
                    const isSelected = c.id === selectedCaseId;
                    return (
                      <TableRow
                        key={c.id}
                        className={isSelected ? 'bg-blue-50/50' : undefined}
                      >
                        <TableCell className="font-mono text-[11px] font-semibold text-slate-900">
                          {c.case_number}
                        </TableCell>
                        <TableCell>
                          <div className="font-medium text-slate-900">{c.title}</div>
                          <div className="text-[11px] text-slate-500">
                            Lead: {c.lead_investigator}
                          </div>
                        </TableCell>
                        <TableCell className="text-[11px]">
                          <div>{c.evidence_count} item(s)</div>
                          <div className="text-slate-500">
                            {c.verified_evidence_count} verified
                          </div>
                        </TableCell>
                        <TableCell>
                          <Badge variant={isSelected ? 'blue' : 'neutral'}>{c.status}</Badge>
                        </TableCell>
                        <TableCell className="text-right">
                          <div className="inline-flex items-center gap-1.5">
                            <Button
                              size="sm"
                              variant={isSelected ? 'secondary' : 'outline'}
                              onClick={() => setSelectedCaseId(c.id)}
                            >
                              {isSelected ? (
                                <>
                                  <CheckCircle2 className="h-3.5 w-3.5 text-blue-700" />
                                  Active
                                </>
                              ) : (
                                'Select'
                              )}
                            </Button>
                            <Button
                              size="sm"
                              variant="ghost"
                              onClick={() => {
                                setSelectedCaseId(c.id);
                                navigate('/');
                              }}
                              title="Open Overview"
                            >
                              <ArrowRight className="h-3.5 w-3.5" />
                            </Button>
                          </div>
                        </TableCell>
                      </TableRow>
                    );
                  })}
                </TableBody>
              </Table>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Selected Case Snapshot */}
      {caseDetail && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center justify-between">
                <span>Selected Case Details: {caseDetail.case_number}</span>
                <Badge variant="cyan">
                  <HardDrive className="h-3 w-3" />
                  {formatBytes(caseDetail.total_evidence_bytes)} Vaulted
                </Badge>
              </CardTitle>
              <CardDescription>{caseDetail.description || 'No description provided.'}</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3 text-xs">
              <div className="grid grid-cols-2 gap-3 rounded-lg bg-slate-50 p-3">
                <div>
                  <span className="text-slate-500">Case UUID</span>
                  <div className="mt-0.5 font-mono text-[11px] text-slate-800">{caseDetail.id}</div>
                </div>
                <div>
                  <span className="text-slate-500">Created</span>
                  <div className="mt-0.5 text-slate-800">{formatDateTime(caseDetail.created_at)}</div>
                </div>
              </div>
              <div className="flex items-center justify-between pt-1">
                <span className="font-medium text-slate-700">
                  Evidence Items ({caseEvidence.length})
                </span>
                <Button size="sm" variant="outline" onClick={() => navigate('/evidence')}>
                  Open Evidence Vault
                </Button>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Recent Case Custody Activity</CardTitle>
              <CardDescription>Latest audit events recorded for {caseDetail.case_number}.</CardDescription>
            </CardHeader>
            <CardContent>
              {caseLogs.length === 0 ? (
                <p className="py-4 text-xs text-slate-500">No audit entries recorded yet.</p>
              ) : (
                <div className="space-y-2">
                  {caseLogs.slice(0, 5).map((log) => (
                    <div
                      key={log.id}
                      className="flex items-center justify-between rounded-lg border border-slate-100 bg-slate-50/70 px-3 py-2 text-xs"
                    >
                      <div>
                        <span className="font-mono font-semibold text-slate-800">{log.action}</span>
                        <span className="ml-2 text-slate-500">by {log.actor}</span>
                      </div>
                      <span className="font-mono text-[11px] text-slate-400">
                        {formatDateTime(log.created_at)}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
