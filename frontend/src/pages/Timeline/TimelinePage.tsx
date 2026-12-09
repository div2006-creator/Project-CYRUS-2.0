import { Suspense, lazy, useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { AlertCircle, ArrowUpRight, Clock } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { EmptyState, LoadingState, PageHeader } from '@/components/common/StatusStates';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { Input, Select } from '@/components/ui/input';
import { useInvestigation } from '@/hooks/useInvestigationContext';
import { entityService } from '@/services/entityService';
import { timelineService } from '@/services/timelineService';
import { formatDateTime } from '@/utils/formatters';

const TimelineDensityChart = lazy(() => import('@/components/charts/TimelineDensityChart'));

export function TimelinePage() {
  const navigate = useNavigate();
  const { selectedCaseId, selectedCase, setSelectedEvidenceId } = useInvestigation();

  const [includeAmbiguous, setIncludeAmbiguous] = useState(true);
  const [eventTypeFilter, setEventTypeFilter] = useState('ALL');
  const [fromDate, setFromDate] = useState('');
  const [toDate, setToDate] = useState('');

  const { data: events = [], isLoading } = useQuery({
    queryKey: ['case-timeline', selectedCaseId, includeAmbiguous],
    queryFn: ({ signal }) =>
      timelineService.listByCase(
        selectedCaseId!,
        { include_ambiguous: includeAmbiguous, limit: 500 },
        signal
      ),
    enabled: Boolean(selectedCaseId),
  });

  const { data: entities = [] } = useQuery({
    queryKey: ['case-entities', selectedCaseId],
    queryFn: ({ signal }) => entityService.listByCase(selectedCaseId!, undefined, signal),
    enabled: Boolean(selectedCaseId),
  });

  const entityMap = useMemo(() => {
    const m = new Map<string, string>();
    entities.forEach((e) => m.set(e.id, e.display_label));
    return m;
  }, [entities]);

  const eventTypes = useMemo(
    () => Array.from(new Set(events.map((e) => e.event_type))).sort(),
    [events]
  );

  const filteredEvents = useMemo(() => {
    return events.filter((ev) => {
      if (eventTypeFilter !== 'ALL' && ev.event_type !== eventTypeFilter) return false;
      if (ev.event_timestamp) {
        const day = ev.event_timestamp.slice(0, 10);
        if (fromDate && day < fromDate) return false;
        if (toDate && day > toDate) return false;
      } else if (fromDate || toDate) {
        return false;
      }
      return true;
    });
  }, [events, eventTypeFilter, fromDate, toDate]);

  const dailyBuckets = useMemo(() => {
    const counts: Record<string, number> = {};
    filteredEvents.forEach((ev) => {
      if (!ev.event_timestamp) return;
      const day = ev.event_timestamp.slice(0, 10);
      counts[day] = (counts[day] || 0) + 1;
    });
    return Object.entries(counts)
      .sort(([a], [b]) => a.localeCompare(b))
      .map(([date, count]) => ({ date, count }));
  }, [filteredEvents]);

  if (!selectedCaseId || !selectedCase) {
    return (
      <div className="space-y-6">
        <PageHeader title="Investigation Timeline" subtitle="Chronological reconstruction from extracted evidence." />
        <EmptyState
          title="No Investigation Selected"
          description="Select or create a case to inspect chronological events."
          action={<Button onClick={() => navigate('/investigations')}>Open Investigations</Button>}
        />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title={`Timeline — ${selectedCase.case_number}`}
        subtitle="Chronological event sequence preserving original timezones and flagging ambiguous/partial dates."
      />

      {/* Filter Bar */}
      <Card>
        <CardContent className="grid grid-cols-1 gap-3 p-4 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <label className="mb-1 block text-[11px] font-medium text-slate-600">Event Type</label>
            <Select value={eventTypeFilter} onChange={(e) => setEventTypeFilter(e.target.value)}>
              <option value="ALL">All Event Types</option>
              {eventTypes.map((et) => (
                <option key={et} value={et}>
                  {et}
                </option>
              ))}
            </Select>
          </div>
          <div>
            <label className="mb-1 block text-[11px] font-medium text-slate-600">From Date</label>
            <Input type="date" value={fromDate} onChange={(e) => setFromDate(e.target.value)} />
          </div>
          <div>
            <label className="mb-1 block text-[11px] font-medium text-slate-600">To Date</label>
            <Input type="date" value={toDate} onChange={(e) => setToDate(e.target.value)} />
          </div>
          <div className="flex items-end">
            <label className="flex h-9 w-full cursor-pointer items-center justify-between rounded-lg border border-slate-300 bg-white px-3 text-xs font-medium text-slate-700">
              <span>Show Ambiguous Dates</span>
              <input
                type="checkbox"
                checked={includeAmbiguous}
                onChange={(e) => setIncludeAmbiguous(e.target.checked)}
                className="h-4 w-4 accent-blue-700"
              />
            </label>
          </div>
        </CardContent>
      </Card>

      {isLoading ? (
        <LoadingState label="Loading chronological timeline..." />
      ) : filteredEvents.length === 0 ? (
        <EmptyState
          title="No Timeline Events Found"
          description="Process timestamped evidence (CDR, bank logs, FIR PDFs, or EXIF photos) or clear date filters."
        />
      ) : (
        <>
          {dailyBuckets.length > 0 && (
            <Suspense fallback={<LoadingState label="Loading temporal density chart..." />}>
              <TimelineDensityChart dailyBuckets={dailyBuckets} />
            </Suspense>
          )}

          <div className="space-y-3">
            {filteredEvents.map((ev) => (
              <Card
                key={ev.id}
                className={ev.is_ambiguous ? 'border-amber-200 bg-amber-50/20' : undefined}
              >
                <CardContent className="p-4">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="inline-flex items-center gap-1 font-mono text-xs font-semibold text-slate-900">
                          <Clock className="h-3.5 w-3.5 text-blue-700" />
                          {ev.event_timestamp
                            ? formatDateTime(ev.event_timestamp)
                            : `UNDATED (${ev.raw_date_text})`}
                        </span>
                        <Badge variant="neutral">{ev.event_type}</Badge>
                        <Badge variant="cyan">{ev.timestamp_precision}</Badge>
                        {ev.original_timezone && (
                          <Badge variant="slate">TZ: {ev.original_timezone}</Badge>
                        )}
                        {ev.is_ambiguous && (
                          <Badge variant="amber">
                            <AlertCircle className="h-3 w-3" />
                            Ambiguous / Partial Date
                          </Badge>
                        )}
                      </div>

                      <h4 className="text-sm font-semibold text-slate-900">{ev.title}</h4>
                      <p className="text-xs leading-relaxed text-slate-600">{ev.description}</p>

                      {ev.involved_entity_ids.length > 0 && (
                        <div className="flex flex-wrap gap-1.5 pt-1">
                          {ev.involved_entity_ids.map((eid) => (
                            <span
                              key={eid}
                              className="rounded border border-slate-200 bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-700"
                            >
                              {entityMap.get(eid) || eid.slice(0, 8)}
                            </span>
                          ))}
                        </div>
                      )}
                    </div>

                    <div className="flex flex-col items-end gap-1.5 text-right text-xs">
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => {
                          setSelectedEvidenceId(ev.evidence_id);
                          navigate('/evidence');
                        }}
                      >
                        {ev.evidence_number}
                        <ArrowUpRight className="h-3.5 w-3.5" />
                      </Button>
                      <span className="font-mono text-[10px] text-slate-500">
                        {ev.original_filename} • {ev.source_location}
                      </span>
                      <span className="font-mono text-[10px] text-slate-400">
                        Raw: &ldquo;{ev.raw_date_text}&rdquo;
                      </span>
                    </div>
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
