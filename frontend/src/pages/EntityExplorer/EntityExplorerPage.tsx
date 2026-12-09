import { useEffect, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { ArrowUpRight, Clock, FileText, Network, Search, Users } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { EmptyState, LoadingState, PageHeader } from '@/components/common/StatusStates';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Input, Select } from '@/components/ui/input';
import { useInvestigation } from '@/hooks/useInvestigationContext';
import { entityService } from '@/services/entityService';
import { graphService } from '@/services/graphService';
import { timelineService } from '@/services/timelineService';
import { formatDateTime } from '@/utils/formatters';

const ENTITY_TYPES = [
  'ALL',
  'PERSON',
  'PHONE',
  'EMAIL',
  'BANK_ACCOUNT',
  'TRANSACTION',
  'LOCATION',
  'IDENTIFIER',
];

export function EntityExplorerPage() {
  const navigate = useNavigate();
  const {
    selectedCaseId,
    selectedCase,
    globalSearch,
    setSelectedEvidenceId,
  } = useInvestigation();

  const [entityTypeFilter, setEntityTypeFilter] = useState('ALL');
  const [localSearch, setLocalSearch] = useState(globalSearch);
  const [selectedEntityId, setSelectedEntityId] = useState<string | null>(null);

  useEffect(() => {
    if (globalSearch) setLocalSearch(globalSearch);
  }, [globalSearch]);

  const { data: entities = [], isLoading } = useQuery({
    queryKey: ['case-entities', selectedCaseId, entityTypeFilter, localSearch],
    queryFn: ({ signal }) =>
      entityService.listByCase(
        selectedCaseId!,
        {
          entity_type: entityTypeFilter === 'ALL' ? undefined : entityTypeFilter,
          q: localSearch.trim() || undefined,
        },
        signal
      ),
    enabled: Boolean(selectedCaseId),
  });

  useEffect(() => {
    if (entities.length === 0) {
      setSelectedEntityId(null);
      return;
    }
    if (!selectedEntityId || !entities.some((e) => e.id === selectedEntityId)) {
      setSelectedEntityId(entities[0].id);
    }
  }, [entities, selectedEntityId]);

  const { data: entityDetail, isLoading: detailLoading } = useQuery({
    queryKey: ['entity-detail', selectedEntityId],
    queryFn: ({ signal }) => entityService.getDetail(selectedEntityId!, signal),
    enabled: Boolean(selectedEntityId),
  });

  const { data: relatedRels = [] } = useQuery({
    queryKey: ['entity-relationships', selectedCaseId, selectedEntityId],
    queryFn: ({ signal }) =>
      graphService.listRelationships(selectedCaseId!, { entity_id: selectedEntityId! }, signal),
    enabled: Boolean(selectedCaseId && selectedEntityId),
  });

  const { data: timeline = [] } = useQuery({
    queryKey: ['case-timeline', selectedCaseId],
    queryFn: ({ signal }) => timelineService.listByCase(selectedCaseId!, undefined, signal),
    enabled: Boolean(selectedCaseId),
  });

  if (!selectedCaseId || !selectedCase) {
    return (
      <div className="space-y-6">
        <PageHeader title="Entity Explorer" subtitle="Inspect canonicalized entities and source provenance." />
        <EmptyState
          title="No Investigation Selected"
          description="Select or create a case to explore extracted entities."
          action={<Button onClick={() => navigate('/investigations')}>Open Investigations</Button>}
        />
      </div>
    );
  }

  const associatedTimeline = selectedEntityId
    ? timeline.filter((t) => t.involved_entity_ids.includes(selectedEntityId))
    : [];

  return (
    <div className="space-y-6">
      <PageHeader
        title={`Entity Explorer — ${selectedCase.case_number}`}
        subtitle="Canonical entities extracted via spaCy NER, deterministic patterns, and structured columns."
      />

      {/* Filter Bar */}
      <Card>
        <CardContent className="flex flex-col gap-3 p-4 sm:flex-row sm:items-center">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-slate-400" />
            <Input
              value={localSearch}
              onChange={(e) => setLocalSearch(e.target.value)}
              placeholder="Filter by display label or canonical value..."
              className="pl-8"
            />
          </div>
          <div className="w-full sm:w-56">
            <Select
              value={entityTypeFilter}
              onChange={(e) => setEntityTypeFilter(e.target.value)}
            >
              {ENTITY_TYPES.map((t) => (
                <option key={t} value={t}>
                  {t === 'ALL' ? 'All Entity Types' : t}
                </option>
              ))}
            </Select>
          </div>
        </CardContent>
      </Card>

      {isLoading ? (
        <LoadingState label="Loading canonical entities..." />
      ) : entities.length === 0 ? (
        <EmptyState
          title="No Entities Found"
          description="Upload and process evidence files in the Evidence Vault to populate entities, or adjust your filter."
          action={<Button onClick={() => navigate('/evidence')}>Go to Evidence Vault</Button>}
        />
      ) : (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          {/* Left Entity List */}
          <Card className="lg:col-span-5">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Users className="h-4 w-4 text-blue-700" />
                Canonical Entities ({entities.length})
              </CardTitle>
              <CardDescription>Select an entity to inspect mentions and source provenance.</CardDescription>
            </CardHeader>
            <CardContent className="max-h-[650px] space-y-2 overflow-y-auto pr-2">
              {entities.map((ent) => {
                const active = ent.id === selectedEntityId;
                return (
                  <button
                    key={ent.id}
                    type="button"
                    onClick={() => setSelectedEntityId(ent.id)}
                    className={`w-full rounded-xl border p-3 text-left transition-colors ${
                      active
                        ? 'border-blue-600 bg-blue-50/70'
                        : 'border-slate-200 bg-white hover:bg-slate-50'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <Badge variant={active ? 'blue' : 'neutral'}>{ent.entity_type}</Badge>
                      <span className="font-mono text-[11px] text-slate-500">
                        {ent.mention_count} mention(s) • {ent.evidence_count} file(s)
                      </span>
                    </div>
                    <div className="mt-1.5 font-semibold text-slate-900">{ent.display_label}</div>
                    <div className="mt-0.5 truncate font-mono text-[11px] text-slate-500">
                      Canonical: {ent.canonical_value}
                    </div>
                  </button>
                );
              })}
            </CardContent>
          </Card>

          {/* Right Entity Provenance Inspector */}
          <div className="space-y-6 lg:col-span-7">
            {detailLoading || !entityDetail ? (
              <Card>
                <CardContent className="p-6">
                  <LoadingState label="Loading entity provenance..." />
                </CardContent>
              </Card>
            ) : (
              <>
                <Card>
                  <CardHeader>
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div>
                        <Badge variant="blue">{entityDetail.entity_type}</Badge>
                        <CardTitle className="mt-2 text-lg">{entityDetail.display_label}</CardTitle>
                        <CardDescription className="font-mono">
                          Canonical: {entityDetail.canonical_value} • Confidence:{' '}
                          {(entityDetail.confidence_score * 100).toFixed(0)}%
                        </CardDescription>
                      </div>
                      <Button size="sm" variant="outline" onClick={() => navigate('/graph')}>
                        <Network className="h-3.5 w-3.5" />
                        Explore in Graph
                      </Button>
                    </div>
                  </CardHeader>
                  <CardContent className="space-y-4 text-xs">
                    <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                      <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                        <div className="font-semibold text-slate-700">Observed Raw Variants</div>
                        <div className="mt-1.5 flex flex-wrap gap-1.5">
                          {entityDetail.observed_variants.map((v) => (
                            <span
                              key={v}
                              className="rounded border border-slate-200 bg-white px-2 py-0.5 font-mono text-[11px]"
                            >
                              {v}
                            </span>
                          ))}
                        </div>
                      </div>
                      <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                        <div className="font-semibold text-slate-700">Canonicalization Reasons</div>
                        <ul className="mt-1.5 list-inside list-disc space-y-0.5 font-mono text-[11px] text-slate-600">
                          {entityDetail.matching_reasons.map((r) => (
                            <li key={r}>{r}</li>
                          ))}
                        </ul>
                      </div>
                    </div>

                    {/* Source Mentions */}
                    <div>
                      <div className="mb-2 flex items-center gap-1.5 font-semibold text-slate-800">
                        <FileText className="h-3.5 w-3.5 text-blue-700" />
                        Source Evidence Mentions ({entityDetail.mentions.length})
                      </div>
                      <div className="max-h-72 space-y-2 overflow-y-auto pr-1">
                        {entityDetail.mentions.map((m) => (
                          <div
                            key={m.id}
                            className="rounded-lg border border-slate-200 bg-slate-50/70 p-3"
                          >
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <div className="flex items-center gap-2">
                                <span className="font-mono font-semibold text-blue-800">
                                  {m.evidence_number}
                                </span>
                                <span className="text-slate-700">{m.original_filename}</span>
                                <Badge variant="cyan">{m.page_or_row_ref}</Badge>
                              </div>
                              <Button
                                size="sm"
                                variant="ghost"
                                onClick={() => {
                                  setSelectedEvidenceId(m.evidence_id);
                                  navigate('/evidence');
                                }}
                              >
                                Open Evidence
                                <ArrowUpRight className="h-3.5 w-3.5" />
                              </Button>
                            </div>
                            <p className="mt-1.5 font-mono text-[11px] text-slate-600">
                              &ldquo;{m.context_snippet}&rdquo;
                            </p>
                            <div className="mt-1 text-[10px] text-slate-400">
                              Extractor: {m.extractor_source} • Matched: &ldquo;{m.matched_text}&rdquo;
                              {m.char_start !== null && ` • chars ${m.char_start}–${m.char_end}`}
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  </CardContent>
                </Card>

                {/* Related Entities & Timeline */}
                <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
                  <Card>
                    <CardHeader>
                      <CardTitle className="flex items-center gap-1.5">
                        <Network className="h-4 w-4 text-blue-700" />
                        Related Entities ({relatedRels.length})
                      </CardTitle>
                    </CardHeader>
                    <CardContent className="max-h-60 space-y-2 overflow-y-auto text-xs">
                      {relatedRels.length === 0 ? (
                        <p className="text-slate-500">No direct relationships recorded.</p>
                      ) : (
                        relatedRels.slice(0, 15).map((rel) => (
                          <div
                            key={rel.id}
                            className="rounded-lg border border-slate-100 bg-slate-50 p-2.5"
                          >
                            <div className="flex items-center justify-between gap-2">
                              <Badge
                                variant={rel.classification === 'OBSERVED' ? 'blue' : 'amber'}
                              >
                                {rel.classification}
                              </Badge>
                              <span className="font-mono text-[10px] text-slate-500">
                                {rel.evidence_number}
                              </span>
                            </div>
                            <div className="mt-1 font-medium text-slate-800">
                              {rel.source_label} →{' '}
                              <span className="font-mono text-blue-700">
                                {rel.relationship_type}
                              </span>{' '}
                              → {rel.target_label}
                            </div>
                          </div>
                        ))
                      )}
                    </CardContent>
                  </Card>

                  <Card>
                    <CardHeader>
                      <CardTitle className="flex items-center gap-1.5">
                        <Clock className="h-4 w-4 text-blue-700" />
                        Associated Timeline Events ({associatedTimeline.length})
                      </CardTitle>
                    </CardHeader>
                    <CardContent className="max-h-60 space-y-2 overflow-y-auto text-xs">
                      {associatedTimeline.length === 0 ? (
                        <p className="text-slate-500">No timeline events linked to this entity.</p>
                      ) : (
                        associatedTimeline.slice(0, 15).map((ev) => (
                          <div
                            key={ev.id}
                            className="rounded-lg border border-slate-100 bg-slate-50 p-2.5"
                          >
                            <div className="flex items-center justify-between gap-2">
                              <span className="font-mono text-[10px] font-semibold text-slate-700">
                                {ev.event_timestamp
                                  ? formatDateTime(ev.event_timestamp)
                                  : ev.raw_date_text}
                              </span>
                              <span className="font-mono text-[10px] text-slate-500">
                                {ev.evidence_number}
                              </span>
                            </div>
                            <div className="mt-1 font-medium text-slate-800">{ev.title}</div>
                          </div>
                        ))
                      )}
                    </CardContent>
                  </Card>
                </div>
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
