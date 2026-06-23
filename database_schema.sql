-- Agentic Application Lifecycle Platform - MVP PostgreSQL schema v0.1
-- Assumption: PostgreSQL 15+ with pgcrypto enabled.

CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE TYPE app_status AS ENUM ('draft', 'active', 'paused', 'retired');
CREATE TYPE lifecycle_phase AS ENUM (
  'idea',
  'requirement',
  'product_design',
  'technical_design',
  'development_planning',
  'testing_planning',
  'release_planning',
  'approved_backlog',
  'development',
  'testing',
  'release',
  'operate',
  'iterate',
  'retire'
);
CREATE TYPE run_status AS ENUM ('queued', 'running', 'waiting_approval', 'succeeded', 'failed', 'cancelled');
CREATE TYPE artifact_status AS ENUM ('draft', 'in_review', 'approved', 'superseded', 'rejected');
CREATE TYPE risk_severity AS ENUM ('low', 'medium', 'high', 'critical');
CREATE TYPE risk_status AS ENUM ('open', 'mitigating', 'accepted', 'resolved', 'rejected');
CREATE TYPE approval_status AS ENUM ('pending', 'approved', 'rejected', 'cancelled', 'expired');
CREATE TYPE tool_risk_level AS ENUM ('R0', 'R1', 'R2', 'R3', 'R4');

CREATE TABLE applications (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  slug TEXT NOT NULL UNIQUE,
  name TEXT NOT NULL,
  description TEXT,
  status app_status NOT NULL DEFAULT 'draft',
  owners JSONB NOT NULL DEFAULT '{}'::jsonb,
  metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_by TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE lifecycle_records (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  application_id UUID NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
  current_phase lifecycle_phase NOT NULL DEFAULT 'idea',
  status run_status NOT NULL DEFAULT 'queued',
  phase_index INT NOT NULL DEFAULT 0,
  context JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE(application_id)
);

CREATE TABLE lifecycle_runs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  application_id UUID NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
  workflow_name TEXT NOT NULL DEFAULT 'mvp_requirement_to_backlog',
  trigger_type TEXT NOT NULL DEFAULT 'user_request',
  input_text TEXT,
  input_refs JSONB NOT NULL DEFAULT '[]'::jsonb,
  requested_by TEXT,
  status run_status NOT NULL DEFAULT 'queued',
  current_step TEXT,
  phase_from lifecycle_phase,
  phase_to lifecycle_phase,
  trace_id TEXT,
  error_message TEXT,
  started_at TIMESTAMPTZ,
  completed_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE lifecycle_transitions (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  lifecycle_run_id UUID REFERENCES lifecycle_runs(id) ON DELETE SET NULL,
  application_id UUID NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
  from_phase lifecycle_phase,
  to_phase lifecycle_phase NOT NULL,
  gate_name TEXT NOT NULL,
  gate_result JSONB NOT NULL DEFAULT '{}'::jsonb,
  status run_status NOT NULL DEFAULT 'queued',
  created_by TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE agent_runs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  lifecycle_run_id UUID NOT NULL REFERENCES lifecycle_runs(id) ON DELETE CASCADE,
  application_id UUID NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
  agent_name TEXT NOT NULL,
  agent_version TEXT NOT NULL DEFAULT '0.1',
  role TEXT,
  status run_status NOT NULL DEFAULT 'queued',
  model TEXT,
  trace_id TEXT,
  input_hash TEXT,
  prompt_version TEXT,
  output_summary TEXT,
  raw_output_ref TEXT,
  token_input INT DEFAULT 0,
  token_output INT DEFAULT 0,
  cost_usd NUMERIC(12,6) DEFAULT 0,
  error_message TEXT,
  started_at TIMESTAMPTZ,
  completed_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE artifacts (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  application_id UUID NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
  lifecycle_run_id UUID REFERENCES lifecycle_runs(id) ON DELETE SET NULL,
  agent_run_id UUID REFERENCES agent_runs(id) ON DELETE SET NULL,
  artifact_type TEXT NOT NULL,
  version INT NOT NULL DEFAULT 1,
  title TEXT NOT NULL,
  status artifact_status NOT NULL DEFAULT 'draft',
  mime_type TEXT NOT NULL DEFAULT 'text/markdown',
  storage_uri TEXT NOT NULL,
  checksum_sha256 TEXT,
  summary TEXT,
  metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_by TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE(application_id, artifact_type, version)
);

CREATE TABLE risks (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  application_id UUID NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
  lifecycle_run_id UUID REFERENCES lifecycle_runs(id) ON DELETE SET NULL,
  source_agent_run_id UUID REFERENCES agent_runs(id) ON DELETE SET NULL,
  severity risk_severity NOT NULL,
  risk_type TEXT NOT NULL,
  title TEXT NOT NULL,
  description TEXT NOT NULL,
  mitigation TEXT,
  owner TEXT,
  status risk_status NOT NULL DEFAULT 'open',
  accepted_by TEXT,
  accepted_at TIMESTAMPTZ,
  due_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE approvals (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  application_id UUID NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
  lifecycle_run_id UUID REFERENCES lifecycle_runs(id) ON DELETE SET NULL,
  approval_type TEXT NOT NULL,
  risk_level tool_risk_level NOT NULL DEFAULT 'R2',
  subject_type TEXT NOT NULL,
  subject_id UUID,
  requested_by TEXT,
  approver TEXT,
  status approval_status NOT NULL DEFAULT 'pending',
  request_payload JSONB NOT NULL DEFAULT '{}'::jsonb,
  decision_reason TEXT,
  requested_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  decided_at TIMESTAMPTZ,
  expires_at TIMESTAMPTZ
);

CREATE TABLE tool_requests (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  application_id UUID NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
  lifecycle_run_id UUID REFERENCES lifecycle_runs(id) ON DELETE SET NULL,
  agent_run_id UUID REFERENCES agent_runs(id) ON DELETE SET NULL,
  tool_name TEXT NOT NULL,
  action TEXT NOT NULL,
  risk_level tool_risk_level NOT NULL,
  status run_status NOT NULL DEFAULT 'queued',
  requires_approval BOOLEAN NOT NULL DEFAULT false,
  approval_id UUID REFERENCES approvals(id) ON DELETE SET NULL,
  input_params JSONB NOT NULL DEFAULT '{}'::jsonb,
  result_ref TEXT,
  error_message TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  executed_at TIMESTAMPTZ
);

CREATE TABLE eval_results (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  application_id UUID NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
  lifecycle_run_id UUID REFERENCES lifecycle_runs(id) ON DELETE SET NULL,
  agent_run_id UUID REFERENCES agent_runs(id) ON DELETE SET NULL,
  artifact_id UUID REFERENCES artifacts(id) ON DELETE SET NULL,
  eval_type TEXT NOT NULL,
  metric_name TEXT NOT NULL,
  score NUMERIC(5,2),
  passed BOOLEAN,
  evaluator TEXT NOT NULL DEFAULT 'human',
  details JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE audit_events (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  application_id UUID REFERENCES applications(id) ON DELETE SET NULL,
  actor_type TEXT NOT NULL,
  actor_id TEXT,
  event_type TEXT NOT NULL,
  subject_type TEXT,
  subject_id UUID,
  event JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_lifecycle_runs_app_status ON lifecycle_runs(application_id, status, created_at DESC);
CREATE INDEX idx_agent_runs_lifecycle_run ON agent_runs(lifecycle_run_id, agent_name);
CREATE INDEX idx_artifacts_app_type ON artifacts(application_id, artifact_type, version DESC);
CREATE INDEX idx_risks_app_status ON risks(application_id, status, severity);
CREATE INDEX idx_approvals_status ON approvals(status, requested_at DESC);
CREATE INDEX idx_tool_requests_run ON tool_requests(lifecycle_run_id, risk_level, status);
CREATE INDEX idx_audit_events_subject ON audit_events(subject_type, subject_id, created_at DESC);
