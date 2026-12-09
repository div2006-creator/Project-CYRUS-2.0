import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { AlertTriangle, ArrowUpRight, Info, Play, SlidersHorizontal } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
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
import { Input, Select } from '@/components/ui/input';
import { useInvestigation } from '@/hooks/useInvestigationContext';
import { extractApiErrorMessage } from '@/services/api';
import { anomalyService } from '@/services/anomalyService';
import { entityService } from '@/services/entityService';
import { evidenceService } from '@/services/evidenceService';
import type { AnomalyThresholds } from '@/types/forensics';
import { formatDateTime } from '@/utils/formatters';

export function AnomaliesPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { selectedCaseId, selectedCase, setSelectedEvidenceId, pushNotification } =
    useInvestigation();

  const [severityFilter, setSeverityFilter] = useState('ALL');
  const [categoryFilter, setCategoryFilter] = useState('ALL');
  const [showConfig, setShowConfig] = useState(false);
  const [thresholds, setThresholds] = useState<AnomalyThresholds>({
    min_comm_frequency: 4,
    burst_window_minutes: 30,
    min_repeated_transfers: 3,
    min_evidence_sources_for_concentration: 3,
    timeline_gap_hours: 72,
  });
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const { data: anomalies = [], isLoading } = useQuery({
    queryKey: ['case-anomalies', selectedCaseId, severityFilter, categoryFilter],
    queryFn: ({ signal }) =>
      anomalyService.listByCase(
        selectedCaseId!,
        {
          severity: severityFilter === 'ALL' ? undefined : severityFilter,
          category: categoryFilter === 'ALL' ? undefined : categoryFilter,
        },
        signal
      ),
    enabled: Boolean(selectedCaseId),
  });

  const { data: evidence = [] } = useQuery({
    queryKey: ['case-evidence', selectedCaseId],
    queryFn: ({ signal }) => evidenceService.listByCase(selectedCaseId!, signal),
    enabled: Boolean(selectedCaseId),
  });

  const { data: entities = [] } = useQuery({
    queryKey: ['case-entities', selectedCaseId],
    queryFn: ({ signal }) => entityService.listByCase(selectedCaseId!, undefined, signal),
    enabled: Boolean(selectedCaseId),
  });

  const evMap = new Map(evidence.map((e) => [e.id, e]));
  const entMap = new Map(entities.map((e) => [e.id, e]));

  const analyzeMutation = useMutation({
    mutationFn: () => anomalyService.analyze(selectedCaseId!, thresholds),
    onSuccess: (res) => {
      setErrorMsg(null);
      setSuccessMsg(`Anomaly analysis completed: ${res.length} investigative lead(s) detected.`);
      queryClient.invalidateQueries({ queryKey: ['case-anomalies', selectedCaseId] });
      queryClient.invalidateQueries({ queryKey: ['case-audit', selectedCaseId] });
      pushNotification({
        title: 'Anomaly Scan Complete',
        detail: `${res.length} lead(s) recorded for ${selectedCase?.case_number}.`,
        tone: 'info',
      });
    },
    onError: (err) => setErrorMsg(extractApiErrorMessage(err)),
  });

  if (!selectedCaseId || !selectedCase) {
    return (
      <div className="space-y-6">
        <PageHeader title="Anomaly Detection" subtitle="Explainable deterministic pattern detection." />
        <EmptyState
          title="No Investigation Selected"
          description="Select or create a case to run deterministic anomaly detection."
          action={<Button onClick={() => navigate('/investigations')}>Open Investigations</Button>}
        />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title={`Anomaly Detection — ${selectedCase.case_number}`}
        subtitle="Deterministic rule-based analysis over extracted communication, financial, entity, and timeline patterns."
        actions={
          <div className="flex items-center gap-2">
            <Button variant="outline" onClick={() => setShowConfig((v) => !v)}>
              <SlidersHorizontal className="h-4 w-4" />
              Thresholds
            </Button>
            <Button
              onClick={() => analyzeMutation.mutate()}
              disabled={analyzeMutation.isPending}
            >
              <Play className="h-4 w-4" />
              {analyzeMutation.isPending ? 'Analyzing...' : 'Run Anomaly Analysis'}
            </Button>
          </div>
        }
      />

      {/* Forensic Notice */}
      <div className="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-900">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
        <div>
          <span className="font-semibold">
            An anomaly is an investigative lead, not proof of wrongdoing.
          </span>{' '}
          All rules evaluate configurable heuristic thresholds against extracted artifacts and document explicit limitations.
        </div>
      </div>

      {errorMsg && <ErrorBanner message={errorMsg} />}
      {successMsg && <SuccessBanner message={successMsg} />}

      {showConfig && (
        <Card>
          <CardHeader>
            <CardTitle>Configurable Detection Thresholds</CardTitle>
            <CardDescription>
              Adjust heuristic parameters before clicking &ldquo;Run Anomaly Analysis&rdquo;.
            </CardDescription>
          </CardHeader>
          <CardContent className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
            <div>
              <label className="mb-1 block text-[11px] font-medium text-slate-600">
                Min Comm Frequency
              </label>
              <Input
                type="number"
                min={2}
                value={thresholds.min_comm_frequency}
                onChange={(e) =>
                  setThresholds((t) => ({ ...t, min_comm_frequency: Number(e.target.value) || 4 }))
                }
              />
            </div>
            <div>
              <label className="mb-1 block text-[11px] font-medium text-slate-600">
                Burst Window (min)
              </label>
              <Input
                type="number"
                min={1}
                value={thresholds.burst_window_minutes}
                onChange={(e) =>
                  setThresholds((t) => ({ ...t, burst_window_minutes: Number(e.target.value) || 30 }))
                }
              />
            </div>
            <div>
              <label className="mb-1 block text-[11px] font-medium text-slate-600">
                Min Repeated Transfers
              </label>
              <Input
                type="number"
                min={2}
                value={thresholds.min_repeated_transfers}
                onChange={(e) =>
                  setThresholds((t) => ({ ...t, min_repeated_transfers: Number(e.target.value) || 3 }))
                }
              />
            </div>
            <div>
              <label className="mb-1 block text-[11px] font-medium text-slate-600">
                Multi-Source Files
              </label>
              <Input
                type="number"
                min={2}
                value={thresholds.min_evidence_sources_for_concentration}
                onChange={(e) =>
                  setThresholds((t) => ({
                    ...t,
                    min_evidence_sources_for_concentration: Number(e.target.value) || 3,
                  }))
                }
              />
            </div>
            <div>
              <label className="mb-1 block text-[11px] font-medium text-slate-600">
                Timeline Gap (hours)
              </label>
              <Input
                type="number"
                min={1}
                value={thresholds.timeline_gap_hours}
                onChange={(e) =>
                  setThresholds((t) => ({ ...t, timeline_gap_hours: Number(e.target.value) || 72 }))
                }
              />
            </div>
          </CardContent>
        </Card>
      )}

      {/* Filters */}
      <Card>
        <CardContent className="grid grid-cols-1 gap-3 p-4 sm:grid-cols-2">
          <div>
            <label className="mb-1 block text-[11px] font-medium text-slate-600">Severity</label>
            <Select value={severityFilter} onChange={(e) => setSeverityFilter(e.target.value)}>
              <option value="ALL">All Severities</option>
              <option value="HIGH">HIGH</option>
              <option value="MEDIUM">MEDIUM</option>
              <option value="LOW">LOW</option>
            </Select>
          </div>
          <div>
            <label className="mb-1 block text-[11px] font-medium text-slate-600">Category</label>
            <Select value={categoryFilter} onChange={(e) => setCategoryFilter(e.target.value)}>
              <option value="ALL">All Categories</option>
              <option value="COMMUNICATION_PATTERN">Communication</option>
              <option value="FINANCIAL_PATTERN">Financial</option>
              <option value="ENTITY_ACTIVITY">Entity Activity</option>
              <option value="TIMELINE_PATTERN">Timeline</option>
            </Select>
          </div>
        </CardContent>
      </Card>

      {isLoading ? (
        <LoadingState label="Loading anomaly findings..." />
      ) : anomalies.length === 0 ? (
        <EmptyState
          title="No Anomaly Findings Recorded"
          description="Click 'Run Anomaly Analysis' to evaluate extracted evidence against deterministic forensic rules."
          icon={<AlertTriangle className="h-5 w-5" />}
        />
      ) : (
        <div className="space-y-4">
          {anomalies.map((a) => (
            <Card key={a.id}>
              <CardHeader>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge
                      variant={
                        a.severity === 'HIGH'
                          ? 'red'
                          : a.severity === 'MEDIUM'
                            ? 'amber'
                            : 'neutral'
                      }
                    >
                      {a.severity}
                    </Badge>
                    <Badge variant="cyan">{a.category}</Badge>
                    <span className="font-mono text-[11px] font-semibold text-slate-600">
                      {a.detection_rule}
                    </span>
                  </div>
                  <span className="font-mono text-[11px] text-slate-400">
                    {formatDateTime(a.detected_at)}
                  </span>
                </div>
                <CardTitle className="mt-1.5 text-base">{a.title}</CardTitle>
              </CardHeader>
              <CardContent className="space-y-3 text-xs">
                <p className="leading-relaxed text-slate-700">{a.description}</p>

                <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                  <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                    <div className="font-semibold text-slate-800">Rule &amp; Confidence Basis</div>
                    <p className="mt-1 text-slate-600">{a.confidence_explanation}</p>
                  </div>
                  <div className="rounded-lg border border-amber-200 bg-amber-50/50 p-3">
                    <div className="font-semibold text-amber-900">Methodological Limitations</div>
                    <p className="mt-1 text-amber-800">{a.limitations}</p>
                  </div>
                </div>

                <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="font-semibold text-slate-600">Supporting Evidence:</span>
                    {a.supporting_evidence_ids.map((eid) => {
                      const ev = evMap.get(eid);
                      return (
                        <Button
                          key={eid}
                          size="sm"
                          variant="outline"
                          className="h-7 px-2 font-mono text-[11px]"
                          onClick={() => {
                            setSelectedEvidenceId(eid);
                            navigate('/evidence');
                          }}
                        >
                          {ev ? ev.evidence_number : eid.slice(0, 8)}
                          <ArrowUpRight className="h-3 w-3" />
                        </Button>
                      );
                    })}
                  </div>

                  {a.related_entity_ids.length > 0 && (
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="font-semibold text-slate-600">Entities:</span>
                      {a.related_entity_ids.slice(0, 5).map((entId) => (
                        <Badge key={entId} variant="slate">
                          {entMap.get(entId)?.display_label || entId.slice(0, 8)}
                        </Badge>
                      ))}
                    </div>
                  )}
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
