import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ArrowUpRight, BrainCircuit, Cpu, HelpCircle, Play, Send } from 'lucide-react';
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
import { entityService } from '@/services/entityService';
import { evidenceService } from '@/services/evidenceService';
import { investigationService } from '@/services/investigationService';
import type { AiObservation } from '@/types/forensics';
import { formatDateTime } from '@/utils/formatters';

function classificationBadge(cls: string) {
  switch (cls) {
    case 'FACT':
      return 'emerald';
    case 'INFERENCE':
      return 'blue';
    case 'HYPOTHESIS':
      return 'amber';
    case 'UNRESOLVED':
      return 'red';
    default:
      return 'neutral';
  }
}

export function AIInvestigationPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const {
    selectedCaseId,
    selectedCase,
    ollama,
    setSelectedEvidenceId,
    pushNotification,
  } = useInvestigation();

  const [useOllama, setUseOllama] = useState(true);
  const [question, setQuestion] = useState('');
  const [clsFilter, setClsFilter] = useState('ALL');
  const [topicFilter, setTopicFilter] = useState('ALL');
  const [latestAnswer, setLatestAnswer] = useState<AiObservation | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const { data: observations = [], isLoading } = useQuery({
    queryKey: ['case-observations', selectedCaseId, clsFilter, topicFilter],
    queryFn: ({ signal }) =>
      investigationService.listObservations(
        selectedCaseId!,
        {
          classification: clsFilter === 'ALL' ? undefined : clsFilter,
          topic: topicFilter === 'ALL' ? undefined : topicFilter,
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

  const investigateMutation = useMutation({
    mutationFn: () =>
      investigationService.investigate(selectedCaseId!, {
        use_ollama: useOllama,
        actor: 'investigator',
      }),
    onSuccess: (res) => {
      setErrorMsg(null);
      setSuccessMsg(
        `Generated ${res.observations.length} observation(s) using ${res.generation_mode}. ${res.note}`
      );
      queryClient.invalidateQueries({ queryKey: ['case-observations', selectedCaseId] });
      queryClient.invalidateQueries({ queryKey: ['case-audit', selectedCaseId] });
      pushNotification({
        title: 'AI Investigation Complete',
        detail: `${res.observations.length} observations (${res.generation_mode}).`,
        tone: 'success',
      });
    },
    onError: (err) => setErrorMsg(extractApiErrorMessage(err)),
  });

  const askMutation = useMutation({
    mutationFn: (qText: string) =>
      investigationService.ask(selectedCaseId!, {
        question: qText,
        use_ollama: useOllama,
        actor: 'investigator',
      }),
    onSuccess: (obs) => {
      setErrorMsg(null);
      setLatestAnswer(obs);
      setQuestion('');
      queryClient.invalidateQueries({ queryKey: ['case-observations', selectedCaseId] });
      queryClient.invalidateQueries({ queryKey: ['case-audit', selectedCaseId] });
    },
    onError: (err) => setErrorMsg(extractApiErrorMessage(err)),
  });

  if (!selectedCaseId || !selectedCase) {
    return (
      <div className="space-y-6">
        <PageHeader title="AI Investigation" subtitle="Evidence-grounded synthesis and forensic Q&A." />
        <EmptyState
          title="No Investigation Selected"
          description="Select or create a case to run deterministic or hybrid AI investigation."
          action={<Button onClick={() => navigate('/investigations')}>Open Investigations</Button>}
        />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title={`AI Investigation — ${selectedCase.case_number}`}
        subtitle="Hybrid evidence-grounded synthesis separating FACT, INFERENCE, HYPOTHESIS, and UNRESOLVED questions."
        actions={
          <div className="flex items-center gap-3">
            <label className="flex items-center gap-1.5 text-xs text-slate-600">
              <input
                type="checkbox"
                checked={useOllama}
                onChange={(e) => setUseOllama(e.target.checked)}
                className="accent-blue-700"
              />
              Allow Local Ollama
            </label>
            <Button
              onClick={() => investigateMutation.mutate()}
              disabled={investigateMutation.isPending}
            >
              <Play className="h-4 w-4" />
              {investigateMutation.isPending ? 'Synthesizing...' : 'Generate Case Investigation'}
            </Button>
          </div>
        }
      />

      {/* Ollama Availability Banner */}
      <div
        className={`flex items-start gap-2.5 rounded-xl border px-4 py-3 text-xs ${
          ollama?.available
            ? 'border-cyan-200 bg-cyan-50 text-cyan-900'
            : 'border-slate-200 bg-slate-100 text-slate-800'
        }`}
      >
        <Cpu className="mt-0.5 h-4 w-4 shrink-0 text-blue-700" />
        <div>
          {ollama?.available ? (
            <span>
              <span className="font-semibold">Local Ollama Connected:</span> Model{' '}
              <span className="font-mono">{ollama.model}</span> is active with strict evidence citation validation.
            </span>
          ) : (
            <span>
              <span className="font-semibold">
                Running in deterministic analysis mode. Local LLM enrichment is currently unavailable.
              </span>{' '}
              {ollama?.reason ? `(${ollama.reason})` : ''}
            </span>
          )}
        </div>
      </div>

      {errorMsg && <ErrorBanner message={errorMsg} />}
      {successMsg && <SuccessBanner message={successMsg} />}

      {/* Grounded Evidence Q&A Panel */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <HelpCircle className="h-4 w-4 text-blue-700" />
            Evidence-Grounded Investigator Query
          </CardTitle>
          <CardDescription>
            Ask factual questions against extracted case records. Queries lacking evidence return UNRESOLVED without fabrication.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (question.trim().length >= 3) {
                askMutation.mutate(question.trim());
              }
            }}
            className="flex flex-col gap-2 sm:flex-row"
          >
            <Input
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="e.g., What communications or fund transfers involve Rohan Kapoor?"
            />
            <Button
              type="submit"
              disabled={question.trim().length < 3 || askMutation.isPending}
              className="shrink-0"
            >
              <Send className="h-4 w-4" />
              {askMutation.isPending ? 'Querying...' : 'Ask Case Evidence'}
            </Button>
          </form>

          {latestAnswer && (
            <div className="rounded-xl border border-blue-200 bg-blue-50/40 p-4 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Badge variant={classificationBadge(latestAnswer.classification)}>
                    {latestAnswer.classification}
                  </Badge>
                  <Badge variant="neutral">{latestAnswer.generation_method}</Badge>
                </div>
                <span className="font-mono text-[10px] text-slate-400">
                  {formatDateTime(latestAnswer.created_at)}
                </span>
              </div>
              <div className="mt-2 font-semibold text-slate-900">{latestAnswer.title}</div>
              <p className="mt-1 whitespace-pre-wrap leading-relaxed text-slate-700">
                {latestAnswer.explanation}
              </p>
              <p className="mt-2 text-[11px] text-slate-500">
                <span className="font-semibold">Uncertainty:</span>{' '}
                {latestAnswer.uncertainty_explanation}
              </p>
              {latestAnswer.supporting_evidence_ids.length > 0 && (
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {latestAnswer.supporting_evidence_ids.map((eid) => (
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
                      {evMap.get(eid)?.evidence_number || eid.slice(0, 8)}
                      <ArrowUpRight className="h-3 w-3" />
                    </Button>
                  ))}
                </div>
              )}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Filters */}
      <Card>
        <CardContent className="grid grid-cols-1 gap-3 p-4 sm:grid-cols-2">
          <div>
            <label className="mb-1 block text-[11px] font-medium text-slate-600">
              Epistemic Classification
            </label>
            <Select value={clsFilter} onChange={(e) => setClsFilter(e.target.value)}>
              <option value="ALL">All Classifications</option>
              <option value="FACT">FACT (Verified in Evidence)</option>
              <option value="INFERENCE">INFERENCE (Pattern Synthesis)</option>
              <option value="HYPOTHESIS">HYPOTHESIS (Requires Verification)</option>
              <option value="UNRESOLVED">UNRESOLVED (Missing Info / Open Questions)</option>
            </Select>
          </div>
          <div>
            <label className="mb-1 block text-[11px] font-medium text-slate-600">Topic</label>
            <Select value={topicFilter} onChange={(e) => setTopicFilter(e.target.value)}>
              <option value="ALL">All Topics</option>
              <option value="CASE_SUMMARY">Case Summary</option>
              <option value="ANOMALY_EXPLANATION">Anomaly Explanations</option>
              <option value="ENTITY_ACTIVITY">Entity Activity</option>
              <option value="RELATIONSHIP_EXPLANATION">Relationship Explanations</option>
              <option value="TIMELINE_SUMMARY">Timeline Summary</option>
              <option value="MISSING_INFO">Missing Information / Gaps</option>
              <option value="INVESTIGATOR_QA">Investigator Q&amp;A</option>
            </Select>
          </div>
        </CardContent>
      </Card>

      {/* Persisted Observations */}
      {isLoading ? (
        <LoadingState label="Loading investigation observations..." />
      ) : observations.length === 0 ? (
        <EmptyState
          title="No Observations Generated Yet"
          description="Click 'Generate Case Investigation' above to synthesize evidence-grounded facts, inferences, hypotheses, and unresolved questions."
          icon={<BrainCircuit className="h-5 w-5" />}
        />
      ) : (
        <div className="space-y-3">
          {observations.map((obs) => (
            <Card key={obs.id}>
              <CardContent className="space-y-2.5 p-4 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant={classificationBadge(obs.classification)}>
                      {obs.classification}
                    </Badge>
                    <Badge variant="cyan">{obs.topic}</Badge>
                    <Badge variant="neutral">{obs.generation_method}</Badge>
                    {obs.model_name && (
                      <span className="font-mono text-[10px] text-slate-500">
                        model: {obs.model_name}
                      </span>
                    )}
                  </div>
                  <span className="font-mono text-[10px] text-slate-400">
                    {formatDateTime(obs.created_at)}
                  </span>
                </div>

                <h4 className="text-sm font-semibold text-slate-900">{obs.title}</h4>
                <p className="whitespace-pre-wrap leading-relaxed text-slate-700">
                  {obs.explanation}
                </p>

                <div className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-[11px] text-slate-600">
                  <span className="font-semibold text-slate-800">Uncertainty / Scope:</span>{' '}
                  {obs.uncertainty_explanation}
                </div>

                <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="font-semibold text-slate-600">Evidence:</span>
                    {obs.supporting_evidence_ids.length === 0 ? (
                      <span className="text-slate-400">None cited</span>
                    ) : (
                      obs.supporting_evidence_ids.map((eid) => (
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
                          {evMap.get(eid)?.evidence_number || eid.slice(0, 8)}
                          <ArrowUpRight className="h-3 w-3" />
                        </Button>
                      ))
                    )}
                  </div>

                  {obs.related_entity_ids.length > 0 && (
                    <div className="flex flex-wrap items-center gap-1">
                      {obs.related_entity_ids.slice(0, 5).map((eid) => (
                        <Badge key={eid} variant="slate">
                          {entMap.get(eid)?.display_label || eid.slice(0, 8)}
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
