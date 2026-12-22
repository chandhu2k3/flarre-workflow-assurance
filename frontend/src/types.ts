export type AssuranceStatus = "not_evaluated" | "verified" | "action_required" | "closed_with_exceptions";
export type ProcessStatus = "in_progress" | "completed";
export type FindingStatus = "open" | "acknowledged" | "escalated" | "resolved" | "dismissed" | "reopened";
export type Severity = "critical" | "high" | "medium" | "low" | "info";
export type Verdict = "pass" | "fail" | "unable_to_evaluate" | "not_applicable";
export type ReviewActionName = "acknowledge" | "escalate" | "resolve" | "dismiss" | "reopen" | "add_note";

export interface Reviewer {
  id: string;
  name: string;
  role: string;
  initials: string;
}

export interface ScenarioMeta {
  code: string;
  name: string;
  short_name: string;
  description: string;
  expected_outcome: string;
  expected_status: string;
  primary_check: string;
  demo_available: boolean;
}

export interface CheckConfig {
  check_key: string;
  title: string;
  description: string;
  check_type: string;
  evaluator_type: string;
  severity: Severity;
  display_order: number;
  parameters: Record<string, unknown>;
  enabled: boolean;
}

export interface PolicyView {
  id: string;
  policy_key: string;
  name: string;
  version: string;
  description: string;
  status: string;
  owner: string;
  effective_at: string;
  approved_by: string | null;
  approved_at: string | null;
  checks: CheckConfig[];
}

export interface MetaResponse {
  tenant: { slug: string; name: string };
  product: { name: string; version: string; synthetic_data: boolean };
  reviewers: Reviewer[];
  semantic: {
    configured_mode: string;
    llm_configured: boolean;
    model: string;
    confidence_threshold: number;
  };
  policy: PolicyView | null;
  scenarios: ScenarioMeta[];
  demo_notice: string;
  authentication: string;
}

export interface ClaimSnapshot {
  claimant_name?: string;
  policy_number?: string;
  loss_type?: string;
  loss_type_label?: string;
  incident_date?: string;
  estimated_loss?: number;
  deductible?: number;
  coverage_limit?: number;
  recommended_settlement?: number;
  currency?: string;
  synthetic?: boolean;
  [key: string]: unknown;
}

export interface EvaluationSummary {
  id: string;
  policy_id: string;
  policy_version: string;
  status: string;
  semantic_evaluator: string;
  triggered_by: string;
  started_at: string;
  completed_at: string | null;
  checks_total: number;
  checks_passed: number;
  checks_failed: number;
  checks_unable_to_evaluate: number;
  checks_not_applicable: number;
  findings_created: number;
  headline: string | null;
}

export interface WorkflowSummary {
  id: string;
  workflow_ref: string;
  title: string;
  scenario_code: string | null;
  scenario_name: string | null;
  synthetic: boolean;
  process_status: ProcessStatus;
  process_status_label: string;
  assurance_status: AssuranceStatus;
  assurance_status_label: string;
  claim: ClaimSnapshot;
  claimant_name: string | null;
  policy_number: string | null;
  loss_type: string | null;
  loss_type_label: string | null;
  estimated_loss: number | null;
  recommended_settlement: number | null;
  coverage_limit: number | null;
  currency: string;
  evaluation: EvaluationSummary | null;
  checks_total: number;
  checks_passed: number;
  checks_failed: number;
  checks_unable_to_evaluate: number;
  checks_not_applicable: number;
  findings_total: number;
  findings_active: number;
  findings_closed: number;
  highest_active_severity: Severity | null;
  highest_active_severity_label: string | null;
  created_at: string;
  updated_at: string;
  started_at: string | null;
  completed_at: string | null;
}

export interface EvidenceItem {
  evidence_id: string;
  kind: string;
  label: string;
  excerpt: string;
  locator?: string | null;
}

export interface TimelineEvent {
  id: number;
  event_id: string;
  event_type: string;
  stage: string;
  stage_label: string;
  event_time: string;
  ingested_at: string;
  source_system: string;
  actor_id: string;
  actor_type: string;
  actor_name: string;
  execution_status: string;
  summary: string;
  input_refs: string[];
  output_refs: string[];
  evidence: EvidenceItem[];
  error_details: Record<string, unknown> | null;
  payload: Record<string, unknown>;
  normalized: Record<string, unknown>;
}

export interface CheckResultView {
  id: string;
  check_key: string;
  title: string;
  check_type: string;
  evaluator_type: string;
  evaluator_label: string;
  severity: Severity;
  severity_label: string;
  verdict: Verdict;
  verdict_label: string;
  summary: string;
  expected: Record<string, unknown>;
  observed: Record<string, unknown>;
  evidence_refs: string[];
  evaluator_version: string;
  evaluated_at: string;
  finding_id: string | null;
}

export interface FindingSummary {
  id: string;
  finding_ref: string;
  workflow_id: string;
  check_key: string;
  title: string;
  description: string;
  severity: Severity;
  severity_label: string;
  status: FindingStatus;
  status_label: string;
  affected_stage: string | null;
  affected_stage_label: string | null;
  recommended_action: string;
  recommended_action_label: string;
  evidence_count: number;
  confidence: number | null;
  evaluator_type: string;
  created_at: string;
  updated_at: string;
}

export interface ConfiguredCheck {
  check_key: string;
  title: string;
  description: string;
  evaluator_type: string;
  severity: Severity;
  display_order: number;
}

export interface WorkflowDetailResponse {
  workflow: WorkflowSummary & { events_count: number };
  evaluation: EvaluationSummary | null;
  checks: CheckResultView[];
  findings: FindingSummary[];
  policy: {
    id: string;
    policy_key: string;
    name: string;
    version: string;
    owner: string;
    effective_at: string;
    approved_by: string | null;
  };
  configured_checks: ConfiguredCheck[];
}

export interface EvidenceView {
  evidence_id: string;
  event_ref: string | null;
  event_db_id: number | null;
  label: string;
  excerpt: string;
  kind: string;
  stage: string | null;
  stage_label: string | null;
  actor_name: string | null;
  event_type: string | null;
  event_time: string | null;
}

export interface Attribution {
  type: string;
  event_ref: string;
  event_db_id: number;
  event_type: string;
  stage: string;
  stage_label: string;
  event_stage: string;
  event_stage_label: string;
  actor_id: string;
  actor_name: string;
  event_time: string;
  reason: string;
  label: string;
}

export interface DownstreamStage {
  stage: string;
  label: string;
  path: string[];
}

export interface Impact {
  type: string;
  basis: string;
  affected_stage: string | null;
  affected_stage_label: string | null;
  downstream_stages: DownstreamStage[];
  note: string;
}

export interface ReviewActionView {
  id: number;
  reviewer_id: string;
  reviewer_name: string;
  reviewer_role: string;
  action: ReviewActionName;
  notes: string | null;
  previous_status: FindingStatus;
  previous_status_label: string;
  new_status: FindingStatus;
  new_status_label: string;
  created_at: string;
}

export interface FindingDetail {
  id: string;
  finding_ref: string;
  workflow_id: string;
  workflow_ref: string | null;
  workflow_title: string | null;
  check_key: string;
  title: string;
  description: string;
  severity: Severity;
  severity_label: string;
  status: FindingStatus;
  status_label: string;
  evidence_refs: string[];
  evidence: EvidenceView[];
  affected_stage: string | null;
  affected_stage_label: string | null;
  source_actor: string | null;
  attribution: Attribution | null;
  confidence: number | null;
  evaluator_type: string;
  evaluator_label: string;
  policy: { id: string; version: string };
  policy_version: string;
  impact: Impact;
  recommended_action: string;
  recommended_action_label: string;
  check_result: {
    title: string;
    check_type: string;
    evaluator_type: string;
    evaluator_version: string;
    verdict: string;
    verdict_label: string;
    summary: string;
    expected: Record<string, unknown>;
    observed: Record<string, unknown>;
  } | null;
  evaluation_id: string;
  evaluation_policy_version: string;
  available_actions: ReviewActionName[];
  review_actions: ReviewActionView[];
  workflow: {
    id: string;
    workflow_ref: string;
    title: string;
    assurance_status: AssuranceStatus;
    assurance_status_label: string;
    process_status: ProcessStatus;
    process_status_label: string;
    scenario_code: string | null;
    claim: ClaimSnapshot;
    synthetic: boolean;
  } | null;
  created_at: string;
  updated_at: string;
  resolved_at: string | null;
  message?: string;
}

export interface FindingListItem extends FindingSummary {
  workflow_ref: string | null;
  workflow_title: string | null;
  workflow_assurance_status: AssuranceStatus | null;
  workflow_scenario_code: string | null;
  description: string;
  evaluator_label: string | null;
  age_hours: number;
}

export interface OverviewResponse {
  metrics: {
    total_workflows: number;
    evaluated_workflows: number;
    eligible_workflows: number;
    verified_workflows: number;
    verified_completion_rate: number | null;
    action_required_workflows: number;
    closed_with_exceptions_workflows: number;
    not_evaluated_workflows: number;
    active_findings: number;
    total_findings: number;
    active_semantic_findings: number;
    active_deterministic_findings: number;
    audit_records: number;
  };
  verified_completion_definition: string;
  active_findings_by_severity: Record<string, number>;
  recent_workflows: WorkflowSummary[];
  scenarios: ScenarioMeta[];
  semantic: {
    configured_mode: string;
    llm_configured: boolean;
    model: string;
  };
  policy: PolicyView | null;
  generated_at: string;
}

export interface SimulationResponse {
  workflow: WorkflowSummary;
  evaluation: EvaluationSummary;
  finding_ids: string[];
  checks: { check_key: string; title: string; verdict: Verdict; severity: Severity }[];
  message: string;
}

export interface AuditRecord {
  id: number;
  seq: number;
  actor_id: string;
  actor_name: string;
  actor_role: string;
  action: string;
  target_type: string;
  target_id: string;
  workflow_id: string | null;
  workflow_ref: string | null;
  finding_id: string | null;
  finding_ref: string | null;
  policy_version: string | null;
  details: Record<string, unknown>;
  prev_hash: string;
  record_hash: string;
  created_at: string;
}

export interface AuditIntegrity {
  valid: boolean;
  records_checked: number;
  broken_at_record_id: number | null;
  last_hash?: string | null;
  message: string;
}

export interface AuditResponse {
  records: AuditRecord[];
  total: number;
  limit: number;
  integrity: AuditIntegrity;
}
