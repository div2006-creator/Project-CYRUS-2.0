import { Suspense, lazy, useCallback, useMemo, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ArrowUpRight, GitBranch, RefreshCw, Route } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import {
  EmptyState,
  ErrorBanner,
  LoadingState,
  PageHeader,
} from '@/components/common/StatusStates';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Select } from '@/components/ui/input';
import { useInvestigation } from '@/hooks/useInvestigationContext';
import { extractApiErrorMessage } from '@/services/api';
import { graphService } from '@/services/graphService';
import type { GraphEdge, GraphNode, ShortestPathResult } from '@/types/forensics';
import { formatDateTime } from '@/utils/formatters';

const LazyCytoscapeCanvas = lazy(async () => {
  const mod = await import('@/components/graph/CytoscapeCanvas');
  return { default: mod.CytoscapeCanvas };
});

export function RelationshipGraphPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { selectedCaseId, selectedCase, setSelectedEvidenceId, pushNotification } =
    useInvestigation();

  const [includeInferred, setIncludeInferred] = useState(true);
  const [entityTypeFilter, setEntityTypeFilter] = useState('ALL');
  const [relTypeFilter, setRelTypeFilter] = useState('ALL');
  const [layoutName, setLayoutName] = useState<'cose' | 'breadthfirst' | 'circle' | 'grid'>('cose');

  const [selectedNode, setSelectedNode] = useState<GraphNode | null>(null);
  const [selectedEdge, setSelectedEdge] = useState<GraphEdge | null>(null);

  const [sourceId, setSourceId] = useState('');
  const [targetId, setTargetId] = useState('');
  const [directedPath, setDirectedPath] = useState(false);
  const [pathResult, setPathResult] = useState<ShortestPathResult | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const {
    data: graph,
    isLoading,
    isError,
    error,
  } = useQuery({
    queryKey: ['case-graph', selectedCaseId, includeInferred, entityTypeFilter],
    queryFn: ({ signal }) =>
      graphService.getGraph(
        selectedCaseId!,
        {
          include_inferred: includeInferred,
          entity_type: entityTypeFilter === 'ALL' ? undefined : entityTypeFilter,
        },
        signal
      ),
    enabled: Boolean(selectedCaseId),
  });

  const rebuildMutation = useMutation({
    mutationFn: () => graphService.build(selectedCaseId!),
    onSuccess: (g) => {
      setErrorMsg(null);
      setPathResult(null);
      queryClient.invalidateQueries({ queryKey: ['case-graph', selectedCaseId] });
      pushNotification({
        title: 'Relationship Graph Rebuilt',
        detail: `${g.observed_edge_count} observed, ${g.inferred_edge_count} inferred edges.`,
        tone: 'success',
      });
    },
    onError: (err) => setErrorMsg(extractApiErrorMessage(err)),
  });

  const pathMutation = useMutation({
    mutationFn: () =>
      graphService.findShortestPath(selectedCaseId!, {
        source_entity_id: sourceId,
        target_entity_id: targetId,
        directed: directedPath,
        include_inferred: includeInferred,
      }),
    onSuccess: (res) => {
      setErrorMsg(null);
      setPathResult(res);
    },
    onError: (err) => setErrorMsg(extractApiErrorMessage(err)),
  });

  const handleSelectNode = useCallback((node: GraphNode | null) => {
    setSelectedNode(node);
  }, []);

  const handleSelectEdge = useCallback((edge: GraphEdge | null) => {
    setSelectedEdge(edge);
  }, []);

  const relationshipTypes = useMemo(() => {
    if (!graph) return [];
    return Array.from(new Set(graph.edges.map((e) => e.relationship_type))).sort();
  }, [graph]);

  const filteredEdges = useMemo(() => {
    if (!graph) return [];
    if (relTypeFilter === 'ALL') return graph.edges;
    return graph.edges.filter((e) => e.relationship_type === relTypeFilter);
  }, [graph, relTypeFilter]);

  const nodeById = useMemo(() => {
    const map = new Map<string, GraphNode>();
    graph?.nodes.forEach((n) => map.set(n.id, n));
    return map;
  }, [graph]);

  const selectedNodeEdges = useMemo(() => {
    if (!selectedNode || !graph) return [];
    return filteredEdges.filter(
      (e) => e.source === selectedNode.id || e.target === selectedNode.id
    );
  }, [selectedNode, graph, filteredEdges]);

  if (!selectedCaseId || !selectedCase) {
    return (
      <div className="space-y-6">
        <PageHeader title="Relationship Graph" subtitle="Interactive NetworkX & Cytoscape investigation graph." />
        <EmptyState
          title="No Investigation Selected"
          description="Select or create a case to inspect evidence-backed relationships."
          action={<Button onClick={() => navigate('/investigations')}>Open Investigations</Button>}
        />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title={`Relationship Graph — ${selectedCase.case_number}`}
        subtitle="Evidence-supported links only. Solid lines = OBSERVED facts; Dashed lines = INFERRED analytical bridges."
        actions={
          <Button
            variant="outline"
            onClick={() => rebuildMutation.mutate()}
            disabled={rebuildMutation.isPending}
          >
            <RefreshCw className={`h-4 w-4 ${rebuildMutation.isPending ? 'animate-spin' : ''}`} />
            {rebuildMutation.isPending ? 'Rebuilding...' : 'Rebuild Graph'}
          </Button>
        }
      />

      {errorMsg && <ErrorBanner message={errorMsg} />}
      {isError && <ErrorBanner message={extractApiErrorMessage(error)} />}

      {/* Controls Bar */}
      <Card>
        <CardContent className="grid grid-cols-1 gap-3 p-4 sm:grid-cols-2 lg:grid-cols-5">
          <div>
            <label className="mb-1 block text-[11px] font-medium text-slate-600">Entity Type</label>
            <Select
              value={entityTypeFilter}
              onChange={(e) => setEntityTypeFilter(e.target.value)}
            >
              <option value="ALL">All Types</option>
              <option value="PERSON">PERSON</option>
              <option value="PHONE">PHONE</option>
              <option value="EMAIL">EMAIL</option>
              <option value="BANK_ACCOUNT">BANK_ACCOUNT</option>
              <option value="TRANSACTION">TRANSACTION</option>
              <option value="LOCATION">LOCATION</option>
            </Select>
          </div>

          <div>
            <label className="mb-1 block text-[11px] font-medium text-slate-600">
              Relationship Type
            </label>
            <Select value={relTypeFilter} onChange={(e) => setRelTypeFilter(e.target.value)}>
              <option value="ALL">All Relationship Types</option>
              {relationshipTypes.map((rt) => (
                <option key={rt} value={rt}>
                  {rt}
                </option>
              ))}
            </Select>
          </div>

          <div>
            <label className="mb-1 block text-[11px] font-medium text-slate-600">Layout</label>
            <Select
              value={layoutName}
              onChange={(e) =>
                setLayoutName(e.target.value as 'cose' | 'breadthfirst' | 'circle' | 'grid')
              }
            >
              <option value="cose">Force-Directed (CoSE)</option>
              <option value="breadthfirst">Hierarchical</option>
              <option value="circle">Circular</option>
              <option value="grid">Grid</option>
            </Select>
          </div>

          <div className="flex items-end">
            <label className="flex h-9 w-full cursor-pointer items-center justify-between rounded-lg border border-slate-300 bg-white px-3 text-xs font-medium text-slate-700">
              <span>Include INFERRED Links</span>
              <input
                type="checkbox"
                checked={includeInferred}
                onChange={(e) => setIncludeInferred(e.target.checked)}
                className="h-4 w-4 accent-blue-700"
              />
            </label>
          </div>

          <div className="flex items-end justify-end gap-2 text-xs text-slate-600">
            <Badge variant="neutral">{graph?.node_count ?? 0} nodes</Badge>
            <Badge variant="blue">{filteredEdges.length} edges</Badge>
          </div>
        </CardContent>
      </Card>

      {isLoading ? (
        <LoadingState label="Building NetworkX relationship graph..." />
      ) : !graph || graph.node_count === 0 ? (
        <EmptyState
          title="No Graph Entities Yet"
          description="Upload and process evidence in the Evidence Vault to populate entities and evidence-backed relationships."
          action={<Button onClick={() => navigate('/evidence')}>Open Evidence Vault</Button>}
        />
      ) : (
        <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
          {/* Cytoscape Interactive Canvas */}
          <div className="space-y-4 xl:col-span-8">
            <Suspense fallback={<LoadingState label="Initializing Cytoscape graph engine..." />}>
              <LazyCytoscapeCanvas
                nodes={graph.nodes}
                edges={filteredEdges}
                layoutName={layoutName}
                highlightedNodeIds={pathResult?.path_found ? pathResult.node_ids : []}
                highlightedEdgeIds={
                  pathResult?.path_found ? pathResult.hops.map((h) => h.relationship_id) : []
                }
                onSelectNode={handleSelectNode}
                onSelectEdge={handleSelectEdge}
              />
            </Suspense>

            {/* Shortest-Path Explorer */}
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Route className="h-4 w-4 text-blue-700" />
                  Shortest-Path Investigation (NetworkX)
                </CardTitle>
                <CardDescription>
                  Trace evidence-backed hops connecting two canonical entities.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-3">
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                  <Select value={sourceId} onChange={(e) => setSourceId(e.target.value)}>
                    <option value="">Select Source Entity...</option>
                    {graph.nodes.map((n) => (
                      <option key={n.id} value={n.id}>
                        [{n.entity_type}] {n.label}
                      </option>
                    ))}
                  </Select>
                  <Select value={targetId} onChange={(e) => setTargetId(e.target.value)}>
                    <option value="">Select Target Entity...</option>
                    {graph.nodes.map((n) => (
                      <option key={n.id} value={n.id}>
                        [{n.entity_type}] {n.label}
                      </option>
                    ))}
                  </Select>
                  <div className="flex items-center gap-2">
                    <label className="flex items-center gap-1.5 text-xs text-slate-600">
                      <input
                        type="checkbox"
                        checked={directedPath}
                        onChange={(e) => setDirectedPath(e.target.checked)}
                        className="accent-blue-700"
                      />
                      Directed
                    </label>
                    <Button
                      className="flex-1"
                      disabled={!sourceId || !targetId || sourceId === targetId || pathMutation.isPending}
                      onClick={() => pathMutation.mutate()}
                    >
                      Find Path
                    </Button>
                  </div>
                </div>

                {pathResult && (
                  <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs">
                    {!pathResult.path_found ? (
                      <p className="text-slate-600">
                        No path found between the selected entities under current filters.
                      </p>
                    ) : (
                      <div className="space-y-2">
                        <div className="font-semibold text-slate-900">
                          Shortest path found ({pathResult.hop_count} hop
                          {pathResult.hop_count === 1 ? '' : 's'})
                        </div>
                        {pathResult.hops.map((hop, idx) => (
                          <div
                            key={`${hop.relationship_id}-${idx}`}
                            className="rounded border border-slate-200 bg-white p-2"
                          >
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <span className="font-medium text-slate-900">
                                {hop.from_label} →{' '}
                                <span className="font-mono text-blue-700">
                                  {hop.relationship_type}
                                </span>{' '}
                                → {hop.to_label}
                              </span>
                              <Badge
                                variant={hop.classification === 'OBSERVED' ? 'blue' : 'amber'}
                              >
                                {hop.classification}
                              </Badge>
                            </div>
                            <p className="mt-1 text-[11px] text-slate-500">
                              {hop.supporting_context}
                            </p>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </CardContent>
            </Card>
          </div>

          {/* Right Inspector Column */}
          <div className="space-y-4 xl:col-span-4">
            {selectedNode ? (
              <Card className="border-blue-200">
                <CardHeader>
                  <Badge variant="blue">{selectedNode.entity_type}</Badge>
                  <CardTitle className="mt-1 text-base">{selectedNode.label}</CardTitle>
                  <CardDescription className="font-mono">
                    {selectedNode.canonical_value}
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-3 text-xs">
                  <div className="grid grid-cols-2 gap-2 rounded-lg bg-slate-50 p-3">
                    <div>
                      <span className="text-slate-500">Degree</span>
                      <div className="font-mono font-semibold">{selectedNode.degree}</div>
                    </div>
                    <div>
                      <span className="text-slate-500">Evidence Files</span>
                      <div className="font-mono font-semibold">{selectedNode.evidence_count}</div>
                    </div>
                    <div>
                      <span className="text-slate-500">Degree Centrality</span>
                      <div className="font-mono font-semibold">
                        {selectedNode.degree_centrality}
                      </div>
                    </div>
                    <div>
                      <span className="text-slate-500">Betweenness</span>
                      <div className="font-mono font-semibold">
                        {selectedNode.betweenness_centrality}
                      </div>
                    </div>
                  </div>

                  <div>
                    <div className="mb-2 font-semibold text-slate-800">
                      Connected Relationships ({selectedNodeEdges.length})
                    </div>
                    <div className="max-h-80 space-y-2 overflow-y-auto pr-1">
                      {selectedNodeEdges.map((e) => {
                        const otherId = e.source === selectedNode.id ? e.target : e.source;
                        const otherLabel = nodeById.get(otherId)?.label || otherId;
                        return (
                          <div
                            key={e.id}
                            className="rounded-lg border border-slate-200 bg-slate-50/70 p-2.5"
                          >
                            <div className="flex items-center justify-between gap-2">
                              <Badge
                                variant={e.classification === 'OBSERVED' ? 'blue' : 'amber'}
                              >
                                {e.classification}
                              </Badge>
                              <button
                                type="button"
                                onClick={() => {
                                  setSelectedEvidenceId(e.evidence_id);
                                  navigate('/evidence');
                                }}
                                className="inline-flex items-center gap-0.5 font-mono text-[11px] font-semibold text-blue-700 hover:underline"
                              >
                                {e.evidence_number}
                                <ArrowUpRight className="h-3 w-3" />
                              </button>
                            </div>
                            <div className="mt-1 font-medium text-slate-900">
                              {e.source === selectedNode.id ? '→' : '←'} {e.relationship_type}{' '}
                              <span className="text-slate-600">{otherLabel}</span>
                            </div>
                            {e.event_timestamp && (
                              <div className="mt-0.5 font-mono text-[10px] text-slate-500">
                                {formatDateTime(e.event_timestamp)}
                              </div>
                            )}
                            <p className="mt-1 text-[11px] text-slate-500">{e.supporting_context}</p>
                          </div>
                        );
                      })}
                    </div>
                  </div>
                </CardContent>
              </Card>
            ) : selectedEdge ? (
              <Card className="border-cyan-200">
                <CardHeader>
                  <Badge variant={selectedEdge.classification === 'OBSERVED' ? 'blue' : 'amber'}>
                    {selectedEdge.classification} RELATIONSHIP
                  </Badge>
                  <CardTitle className="mt-1 text-base">
                    {selectedEdge.relationship_type}
                  </CardTitle>
                  <CardDescription>
                    {nodeById.get(selectedEdge.source)?.label} →{' '}
                    {nodeById.get(selectedEdge.target)?.label}
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-3 text-xs">
                  <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                    <div className="font-semibold text-slate-700">Supporting Context</div>
                    <p className="mt-1 text-slate-600">{selectedEdge.supporting_context}</p>
                  </div>
                  <div className="flex items-center justify-between rounded-lg border border-slate-200 bg-slate-50 p-3">
                    <div>
                      <div className="text-slate-500">Source Evidence</div>
                      <div className="font-mono font-semibold text-slate-900">
                        {selectedEdge.evidence_number} ({selectedEdge.original_filename})
                      </div>
                    </div>
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => {
                        setSelectedEvidenceId(selectedEdge.evidence_id);
                        navigate('/evidence');
                      }}
                    >
                      Open
                    </Button>
                  </div>
                  {selectedEdge.event_timestamp && (
                    <div className="text-[11px] text-slate-500">
                      Timestamp: <span className="font-mono">{selectedEdge.event_timestamp}</span>
                    </div>
                  )}
                </CardContent>
              </Card>
            ) : (
              <Card>
                <CardHeader>
                  <CardTitle className="flex items-center gap-2">
                    <GitBranch className="h-4 w-4 text-blue-700" />
                    Graph Inspector
                  </CardTitle>
                  <CardDescription>
                    Click any node or edge in the canvas to inspect centrality, connected entities, and supporting evidence.
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-2 text-xs text-slate-600">
                  <div className="flex justify-between">
                    <span>Connected Components</span>
                    <span className="font-mono font-semibold">{graph.connected_components}</span>
                  </div>
                  <div className="flex justify-between">
                    <span>Isolated Entities</span>
                    <span className="font-mono font-semibold">{graph.isolated_nodes}</span>
                  </div>
                  <div className="flex justify-between">
                    <span>Observed Edges</span>
                    <span className="font-mono font-semibold">{graph.observed_edge_count}</span>
                  </div>
                  <div className="flex justify-between">
                    <span>Inferred Edges</span>
                    <span className="font-mono font-semibold">{graph.inferred_edge_count}</span>
                  </div>
                </CardContent>
              </Card>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
