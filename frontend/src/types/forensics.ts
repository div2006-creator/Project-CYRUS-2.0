export interface HealthStatus {
  status: string;
  service: string;
  phase: string;
  database: string;
  detail?: string;
}

export interface CaseSummary {
  id: string;
  case_number: string;
  title: string;
  description: string | null;
  lead_investigator: string;
  status: string;
  evidence_count: number;
  verified_evidence_count: number;
  created_at: string;
  updated_at: string;
}

export interface CaseDetail extends CaseSummary {
  total_evidence_bytes: number;
}

export interface CaseCreateInput {
  title: string;
  description?: string;
  lead_investigator: string;
  case_number?: string;
}

export interface EvidenceProcessingRun {
  id: string;
  evidence_id: string;
  stage: string;
  status: string;
  records_extracted: number;
  duration_ms: number;
  details_json: Record<string, unknown>;
  error_message: string | null;
  started_at: string;
  completed_at: string | null;
}

export interface EvidenceItem {
  id: string;
  case_id: string;
  evidence_number: string;
  original_filename: string;
  stored_path: string;
  mime_type: string;
  file_extension: string;
  file_size_bytes: number;
  sha256_hash: string;
  uploaded_by: string;
  notes: string | null;
  uploaded_at: string;
  processing_status: string;
  last_verified_at: string | null;
  last_integrity_status: string;
  metadata_json: Record<string, unknown>;
}

export interface EvidenceDetail extends EvidenceItem {
  processing_runs: EvidenceProcessingRun[];
}

export interface IntegrityVerificationResult {
  evidence_id: string;
  evidence_number: string;
  file_exists: boolean;
  is_intact: boolean;
  expected_sha256: string;
  computed_sha256: string | null;
  integrity_status: string;
  verified_at: string;
}

export interface ProcessingResult {
  evidence_id: string;
  evidence_number: string;
  processing_status: string;
  artifacts_count: number;
  entities_mentions_count: number;
  timeline_events_count: number;
  warnings: string[];
  error_message: string | null;
}

export interface ExtractedArtifact {
  id: string;
  evidence_id: string;
  artifact_type: string;
  page_or_row_ref: string;
  raw_text: string;
  structured_data: Record<string, unknown> | null;
  char_offset_start: number | null;
  char_offset_end: number | null;
  created_at: string;
}

export interface EntitySummary {
  id: string;
  case_id: string;
  entity_type: string;
  canonical_value: string;
  display_label: string;
  confidence_score: number;
  matching_reasons: string[];
  observed_variants: string[];
  attributes_json: Record<string, unknown>;
  is_verified: boolean;
  mention_count: number;
  evidence_count: number;
  created_at: string;
  updated_at: string;
}

export interface EntityMentionWithSource {
  id: string;
  entity_id: string;
  evidence_id: string;
  evidence_number: string;
  original_filename: string;
  artifact_id: string;
  artifact_type: string;
  page_or_row_ref: string;
  matched_text: string;
  normalized_value: string;
  extractor_source: string;
  confidence_score: number;
  matching_reason: string;
  context_snippet: string;
  char_start: number | null;
  char_end: number | null;
  created_at: string;
}

export interface EntityDetail extends EntitySummary {
  mentions: EntityMentionWithSource[];
}

export interface TimelineEvent {
  id: string;
  case_id: string;
  evidence_id: string;
  evidence_number: string;
  original_filename: string;
  artifact_id: string | null;
  event_timestamp: string | null;
  timestamp_precision: string;
  is_ambiguous: boolean;
  has_explicit_time: boolean;
  original_timezone: string | null;
  raw_date_text: string;
  source_location: string;
  event_type: string;
  title: string;
  description: string;
  involved_entity_ids: string[];
  created_at: string;
}

export interface GraphNode {
  id: string;
  entity_type: string;
  label: string;
  canonical_value: string;
  confidence_score: number;
  mention_count: number;
  evidence_count: number;
  degree: number;
  in_degree: number;
  out_degree: number;
  degree_centrality: number;
  betweenness_centrality: number;
}

export interface GraphEdge {
  id: string;
  source: string;
  target: string;
  relationship_type: string;
  classification: 'OBSERVED' | 'INFERRED' | string;
  evidence_id: string;
  evidence_number: string;
  original_filename: string;
  artifact_id: string | null;
  event_timestamp: string | null;
  confidence_score: number;
  supporting_context: string;
  properties_json: Record<string, unknown>;
}

export interface CaseGraph {
  case_id: string;
  node_count: number;
  edge_count: number;
  observed_edge_count: number;
  inferred_edge_count: number;
  connected_components: number;
  isolated_nodes: number;
  nodes: GraphNode[];
  edges: GraphEdge[];
}

export interface RelationshipDetail {
  id: string;
  case_id: string;
  source_entity_id: string;
  source_label: string;
  source_entity_type: string;
  target_entity_id: string;
  target_label: string;
  target_entity_type: string;
  relationship_type: string;
  classification: 'OBSERVED' | 'INFERRED' | string;
  evidence_id: string;
  evidence_number: string;
  original_filename: string;
  artifact_id: string | null;
  event_timestamp: string | null;
  confidence_score: number;
  weight: number;
  supporting_context: string;
  properties_json: Record<string, unknown>;
  created_at: string;
}

export interface PathHop {
  from_entity_id: string;
  from_label: string;
  to_entity_id: string;
  to_label: string;
  relationship_id: string;
  relationship_type: string;
  classification: string;
  evidence_id: string;
  artifact_id: string | null;
  supporting_context: string;
}

export interface ShortestPathResult {
  case_id: string;
  source_entity_id: string;
  target_entity_id: string;
  path_found: boolean;
  hop_count: number;
  node_ids: string[];
  nodes: Array<{ id: string; entity_type: string; label: string }>;
  hops: PathHop[];
}

export interface AnomalyThresholds {
  min_comm_frequency?: number;
  burst_window_minutes?: number;
  min_burst_interactions?: number;
  off_hours_start?: number;
  off_hours_end?: number;
  min_repeated_transfers?: number;
  min_txns_for_amount_stats?: number;
  amount_zscore_threshold?: number;
  min_evidence_sources_for_concentration?: number;
  min_hub_degree?: number;
  timeline_gap_hours?: number;
}

export interface AnomalyFinding {
  id: string;
  case_id: string;
  category: string;
  severity: 'LOW' | 'MEDIUM' | 'HIGH' | string;
  detection_rule: string;
  title: string;
  description: string;
  supporting_evidence_ids: string[];
  relevant_artifact_ids: string[];
  related_entity_ids: string[];
  confidence_explanation: string;
  limitations: string;
  thresholds_used: Record<string, unknown>;
  detected_at: string;
}

export interface AiObservation {
  id: string;
  case_id: string;
  classification: 'FACT' | 'INFERENCE' | 'HYPOTHESIS' | 'UNRESOLVED' | string;
  topic: string;
  title: string;
  explanation: string;
  supporting_evidence_ids: string[];
  supporting_artifact_ids: string[];
  related_entity_ids: string[];
  uncertainty_explanation: string;
  generation_method: string;
  model_name: string | null;
  created_at: string;
}

export interface InvestigationRunResult {
  case_id: string;
  generation_mode: string;
  note: string;
  observations: AiObservation[];
}

export interface OllamaStatus {
  available: boolean;
  model: string;
  reason: string;
}

export interface InvestigationReport {
  id: string;
  case_id: string;
  report_number: string;
  title: string;
  is_synthetic_demo: boolean;
  generated_by: string;
  generation_mode: string;
  pdf_path: string;
  pdf_sha256: string;
  pdf_size_bytes: number;
  summary_json: Record<string, unknown>;
  generated_at: string;
}

export interface ReportCreateInput {
  title?: string;
  is_synthetic_demo?: boolean;
  generated_by?: string;
}

export interface AuditLogEntry {
  id: number;
  case_id: string | null;
  evidence_id: string | null;
  actor: string;
  action: string;
  details_json: Record<string, unknown>;
  created_at: string;
}
