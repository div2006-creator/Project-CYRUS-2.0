import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { ArrowUpRight, ScrollText } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { EmptyState, LoadingState, PageHeader } from '@/components/common/StatusStates';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Select } from '@/components/ui/input';
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table';
import { useInvestigation } from '@/hooks/useInvestigationContext';
import { auditService } from '@/services/auditService';
import { formatDateTime } from '@/utils/formatters';

export function AuditLogsPage() {
  const navigate = useNavigate();
  const { selectedCaseId, selectedCase, cases, setSelectedEvidenceId } = useInvestigation();
  const [scope, setScope] = useState<'case' | 'all'>(selectedCaseId ? 'case' : 'all');

  const caseMap = new Map(cases.map((c) => [c.id, c.case_number]));

  const { data: logs = [], isLoading } = useQuery({
    queryKey: ['audit-logs', scope, selectedCaseId],
    queryFn: ({ signal }) => {
      if (scope === 'case' && selectedCaseId) {
        return auditService.listByCase(selectedCaseId, { limit: 200 }, signal);
      }
      return auditService.listAll({ limit: 200 }, signal);
    },
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Audit Logs"
        subtitle="Immutable chain-of-custody and forensic processing event log persisted in PostgreSQL."
        actions={
          <div className="w-56">
            <Select
              value={scope}
              onChange={(e) => setScope(e.target.value as 'case' | 'all')}
            >
              {selectedCaseId && (
                <option value="case">
                  Selected Case ({selectedCase?.case_number})
                </option>
              )}
              <option value="all">All System Audit Events</option>
            </Select>
          </div>
        }
      />

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <ScrollText className="h-4 w-4 text-blue-700" />
            Chain-of-Custody Log Stream ({logs.length})
          </CardTitle>
          <CardDescription>
            Every case creation, upload, SHA-256 verification, extraction, anomaly run, AI query, and report export is logged.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {isLoading ? (
            <LoadingState label="Loading persistent audit logs..." />
          ) : logs.length === 0 ? (
            <EmptyState
              title="No Audit Events Found"
              description="System and chain-of-custody events will appear here as investigations progress."
            />
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>ID</TableHead>
                  <TableHead>Timestamp</TableHead>
                  <TableHead>Event Type</TableHead>
                  <TableHead>Actor</TableHead>
                  <TableHead>Case</TableHead>
                  <TableHead>Evidence</TableHead>
                  <TableHead>Details</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {logs.map((log) => (
                  <TableRow key={log.id}>
                    <TableCell className="font-mono text-[11px] text-slate-400">
                      #{log.id}
                    </TableCell>
                    <TableCell className="whitespace-nowrap font-mono text-[11px] text-slate-600">
                      {formatDateTime(log.created_at)}
                    </TableCell>
                    <TableCell>
                      <Badge
                        variant={
                          log.action.includes('FAILED') ||
                          log.action.includes('REJECTED') ||
                          log.action.includes('MISMATCH')
                            ? 'red'
                            : log.action.includes('VERIFIED') || log.action.includes('UPLOADED')
                              ? 'emerald'
                              : 'blue'
                        }
                      >
                        {log.action}
                      </Badge>
                    </TableCell>
                    <TableCell className="text-xs font-medium text-slate-800">
                      {log.actor}
                    </TableCell>
                    <TableCell className="font-mono text-[11px]">
                      {log.case_id ? caseMap.get(log.case_id) || log.case_id.slice(0, 8) : '—'}
                    </TableCell>
                    <TableCell>
                      {log.evidence_id ? (
                        <Button
                          size="sm"
                          variant="ghost"
                          className="h-7 px-2 font-mono text-[11px] text-blue-700"
                          onClick={() => {
                            setSelectedEvidenceId(log.evidence_id);
                            navigate('/evidence');
                          }}
                        >
                          {log.evidence_id.slice(0, 8)}
                          <ArrowUpRight className="h-3 w-3" />
                        </Button>
                      ) : (
                        <span className="text-slate-400">—</span>
                      )}
                    </TableCell>
                    <TableCell className="max-w-md font-mono text-[11px] text-slate-600">
                      {JSON.stringify(log.details_json)}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
