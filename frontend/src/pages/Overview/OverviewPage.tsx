import { Suspense, lazy } from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  AlertTriangle,
  BrainCircuit,
  Clock,
  FileCheck2,
  FileSearch,
  FolderPlus,
  Network,
  Users,
} from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { EmptyState, LoadingState, PageHeader } from '@/components/common/StatusStates';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { useInvestigation } from '@/hooks/useInvestigationContext';
import { anomalyService } from '@/services/anomalyService';
import { auditService } from '@/services/auditService';
import { caseService } from '@/services/caseService';
import { entityService } from '@/services/entityService';
import { evidenceService } from '@/services/evidenceService';
import { graphService } from '@/services/graphService';
import { investigationService } from '@/services/investigationService';
import { reportService } from '@/services/reportService';
import { timelineService } from '@/services/timelineService';
import { formatBytes, formatDateTime, truncateHash } from '@/utils/formatters';

const OverviewCharts = lazy(() => import('@/components/charts/OverviewCharts'));

export function OverviewPage() {
  const navigate = useNavigate();
  const { selectedCaseId, selectedCase, casesLoading } = useInvestigation();

  const { data: caseDetail, isLoading: detailLoading } = useQuery({
    queryKey: ['case-detail', selectedCaseId],
    queryFn: ({ signal }) => caseService.getById(selectedCaseId!, signal),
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

  const { data: timeline = [] } = useQuery({
    queryKey: ['case-timeline', selectedCaseId],
    queryFn: ({ signal }) => timelineService.listByCase(selectedCaseId!, undefined, signal),
    enabled: Boolean(selectedCaseId),
  });

  const { data: graph } = useQuery({
    queryKey: ['case-graph', selectedCaseId],
    queryFn: ({ signal }) => graphService.getGraph(selectedCaseId!, { include_inferred: true }, signal),
    enabled: Boolean(selectedCaseId),
  });

  const { data: anomalies = [] } = useQuery({
    queryKey: ['case-anomalies', selectedCaseId],
    queryFn: ({ signal }) => anomalyService.listByCase(selectedCaseId!, undefined, signal),
    enabled: Boolean(selectedCaseId),
  });

  const { data: observations = [] } = useQuery({
    queryKey: ['case-observations', selectedCaseId],
    queryFn: ({ signal }) => investigationService.listObservations(selectedCaseId!, undefined, signal),
    enabled: Boolean(selectedCaseId),
  });

  const { data: reports = [] } = useQuery({
    queryKey: ['case-reports', selectedCaseId],
    queryFn: ({ signal }) => reportService.listByCase(selectedCaseId!, signal),
    enabled: Boolean(selectedCaseId),
  });

  const { data: auditLogs = [] } = useQuery({
    queryKey: ['case-audit', selectedCaseId],
    queryFn: ({ signal }) => auditService.listByCase(selectedCaseId!, { limit: 12 }, signal),
    enabled: Boolean(selectedCaseId),
  });

  if (casesLoading || (selectedCaseId && detailLoading)) {
    return <LoadingState label="Loading investigation overview..." />;
  }

  if (!selectedCaseId || !selectedCase) {
    return (
      <div className="space-y-6">
        <PageHeader
          title="Investigation Overview"
          subtitle="Unified forensic summary from PostgreSQL evidence records."
        />
        <EmptyState
          title="No Investigation Selected"
          description="Create your first investigation case to begin uploading digital evidence, extracting entities, and generating forensic intelligence."
          action={
            <Button onClick={() => navigate('/investigations')}>
              <FolderPlus className="h-4 w-4" />
              Create Investigation Case
            </Button>
          }
        />
      </div>
    );
  }

  const processedCount = evidence.filter((e) => e.processing_status === 'COMPLETED').length;

  // Real data aggregation for Recharts (never invented)
  const entityTypeChartData = Object.entries(
    entities.reduce<Record<string, number>>((acc, e) => {
      acc[e.entity_type] = (acc[e.entity_type] || 0) + 1;
      return acc;
    }, {})
  ).map(([type, count]) => ({ type, count }));

  const evidenceStatusChartData = Object.entries(
    evidence.reduce<Record<string, number>>((acc, e) => {
      acc[e.processing_status] = (acc[e.processing_status] || 0) + 1;
      return acc;
    }, {})
  ).map(([status, count]) => ({ status, count }));

  const metrics = [
    {
      label: 'Evidence Items',
      value: caseDetail?.evidence_count ?? evidence.length,
      sub: `${processedCount} processed`,
      icon: FileSearch,
      to: '/evidence',
    },
    {
      label: 'Canonical Entities',
      value: entities.length,
      sub: 'Cross-evidence matched',
      icon: Users,
      to: '/entities',
    },
    {
      label: 'Relationships',
      value: graph?.edge_count ?? 0,
      sub: `${graph?.observed_edge_count ?? 0} observed / ${graph?.inferred_edge_count ?? 0} inferred`,
      icon: Network,
      to: '/graph',
    },
    {
      label: 'Timeline Events',
      value: timeline.length,
      sub: `${timeline.filter((t) => t.is_ambiguous).length} ambiguous`,
      icon: Clock,
      to: '/timeline',
    },
    {
      label: 'Anomaly Leads',
      value: anomalies.length,
      sub: `${anomalies.filter((a) => a.severity === 'HIGH').length} high severity`,
      icon: AlertTriangle,
      to: '/anomalies',
    },
    {
      label: 'Forensic Reports',
      value: reports.length,
      sub: `${observations.length} AI observations`,
      icon: FileCheck2,
      to: '/reports',
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title={`${selectedCase.case_number} — ${selectedCase.title}`}
        subtitle={
          selectedCase.description ||
          `Lead Investigator: ${selectedCase.lead_investigator} • Status: ${selectedCase.status}`
        }
        actions={
          <div className="flex items-center gap-2">
            <Badge variant="neutral">ID: {selectedCase.id.slice(0, 8)}</Badge>
            <Button size="sm" variant="outline" onClick={() => navigate('/evidence')}>
              Upload Evidence
            </Button>
            <Button size="sm" onClick={() => navigate('/reports')}>
              Generate PDF Report
            </Button>
          </div>
        }
      />

      {/* Real Backend KPI Grid */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
        {metrics.map(({ label, value, sub, icon: Icon, to }) => (
          <Card
            key={label}
            onClick={() => navigate(to)}
            className="cursor-pointer transition-colors hover:border-blue-300"
          >
            <CardContent className="p-4">
              <div className="flex items-center justify-between text-slate-500">
                <span className="text-[11px] font-semibold uppercase tracking-wider">{label}</span>
                <Icon className="h-4 w-4 text-blue-700" />
              </div>
              <div className="mt-2 text-2xl font-bold text-slate-900">{value}</div>
              <div className="mt-0.5 text-[11px] text-slate-500">{sub}</div>
            </CardContent>
          </Card>
        ))}
      </div>

      {/* Real Data Charts (lazy-loaded Recharts chunk) */}
      <Suspense fallback={<LoadingState label="Loading visual charts..." />}>
        <OverviewCharts
          entityTypeChartData={entityTypeChartData}
          evidenceStatusChartData={evidenceStatusChartData}
        />
      </Suspense>

      {/* Recent Evidence, Observations, and Custody Activity */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <Card>
          <CardHeader>
            <CardTitle>Recent Evidence Uploads</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2.5">
            {evidence.length === 0 ? (
              <p className="text-xs text-slate-500">No evidence uploaded.</p>
            ) : (
              evidence.slice(0, 5).map((ev) => (
                <div
                  key={ev.id}
                  className="rounded-lg border border-slate-100 bg-slate-50/70 p-2.5 text-xs"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono font-semibold text-slate-900">
                      {ev.evidence_number}
                    </span>
                    <Badge variant={ev.processing_status === 'COMPLETED' ? 'emerald' : 'neutral'}>
                      {ev.processing_status}
                    </Badge>
                  </div>
                  <div className="mt-1 truncate font-medium text-slate-700">
                    {ev.original_filename}
                  </div>
                  <div className="mt-1 flex items-center justify-between font-mono text-[10px] text-slate-500">
                    <span>{formatBytes(ev.file_size_bytes)}</span>
                    <span>{truncateHash(ev.sha256_hash, 10, 6)}</span>
                  </div>
                </div>
              ))
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <BrainCircuit className="h-4 w-4 text-blue-700" />
              Recent Observations
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2.5">
            {observations.length === 0 ? (
              <p className="text-xs text-slate-500">
                No AI investigation observations generated yet.
              </p>
            ) : (
              observations.slice(0, 5).map((obs) => (
                <div
                  key={obs.id}
                  className="rounded-lg border border-slate-100 bg-slate-50/70 p-2.5 text-xs"
                >
                  <div className="flex items-center justify-between gap-2">
                    <Badge
                      variant={
                        obs.classification === 'FACT'
                          ? 'emerald'
                          : obs.classification === 'INFERENCE'
                            ? 'blue'
                            : obs.classification === 'HYPOTHESIS'
                              ? 'amber'
                              : 'red'
                      }
                    >
                      {obs.classification}
                    </Badge>
                    <span className="text-[10px] text-slate-400">{obs.topic}</span>
                  </div>
                  <div className="mt-1 font-medium text-slate-800">{obs.title}</div>
                </div>
              ))
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Case Activity History</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2">
            {auditLogs.length === 0 ? (
              <p className="text-xs text-slate-500">No audit history recorded.</p>
            ) : (
              auditLogs.slice(0, 6).map((log) => (
                <div
                  key={log.id}
                  className="flex items-start justify-between gap-2 border-b border-slate-100 pb-2 text-xs last:border-0"
                >
                  <div>
                    <div className="font-mono text-[11px] font-semibold text-slate-800">
                      {log.action}
                    </div>
                    <div className="text-[11px] text-slate-500">Actor: {log.actor}</div>
                  </div>
                  <span className="shrink-0 font-mono text-[10px] text-slate-400">
                    {formatDateTime(log.created_at)}
                  </span>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
