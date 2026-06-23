# Agentic Application Lifecycle Platform MVP Implementation Spec

版本 0.1 | 实施规格 | 适用于 MVP 开发启动

本文档承接 `Agentic Application Lifecycle Architecture v0.1`，把架构基线进一步固化为可开发的 MVP 实施规格。目标是让工程团队可以开始建仓、拆任务、写迁移、实现 API、落地 Agent Runtime、接入 Tool Gateway，并跑通第一条端到端闭环。

![MVP 服务架构](mvp_service_architecture.png)

## 0. 文档控制

| 项目 | 内容 |
| --- | --- |
| 文档名称 | Agentic Application Lifecycle Platform MVP Implementation Spec |
| 版本 | 0.1 |
| 状态 | 可用于 MVP 开发启动和 Sprint 0 评审 |
| 适用对象 | 平台工程、后端、前端、Agent 工程、测试、安全、SRE |
| 上游文档 | Agentic Application Lifecycle Architecture v0.1 |
| 关键假设 | 当前未绑定具体内部项目、Git 平台、需求平台、CI/CD 平台和监控系统；MVP 先用可替换适配器。 |
| 日期 | 2026-06-23 |

## 1. 实施结论

MVP 可以直接开发，但范围必须收敛为低风险闭环：

```text
应用创建
  -> 需求输入
  -> PRD Agent
  -> Architecture Agent
  -> Engineering Planning Agent
  -> QA Agent
  -> Release Agent
  -> Review Agent
  -> 人工审批
  -> 创建 Backlog Issue 或导出生命周期交付包
```

MVP 不做自动 merge、自动生产发布、自动数据库迁移、自动权限变更、自动删除数据和自动对外通知。所有写工具调用必须进入 Tool Gateway；R3/R4 在 MVP 中只允许创建审批或直接阻断。

## 2. 技术选型基线

| 层 | MVP 选择 | 理由 | 可替换项 |
| --- | --- | --- | --- |
| API 服务 | Python 3.12+ + FastAPI | 与 Agent Runtime 生态一致，开发效率高。 | Node.js / Go |
| ORM / Migration | SQLAlchemy 2.x + Alembic | 适合快速开发 PostgreSQL 结构。 | Prisma / Django ORM |
| 数据库 | PostgreSQL 15+ | 适合事务状态机、审计、JSONB 上下文。 | MySQL / CockroachDB |
| Artifact 存储 | S3 兼容对象存储或本地 MinIO | Artifact 应独立于关系表存储和版本化。 | Git-backed docs / 内部文档系统 |
| Agent Runtime | OpenAI Agents SDK | 适合 Agent、工具、handoff、guardrails、tracing。 | LangGraph / 自研 runtime |
| Workflow | MVP 固定工作流 + DB 状态机 | 第一版降低复杂度，避免动态自治失控。 | LangGraph StateGraph |
| 异步任务 | Celery / RQ / Dramatiq 任一 | Agent run 和工具调用需要后台执行。 | Temporal / Argo Workflows |
| UI | React / Next.js | 快速实现 Console、Artifact Viewer 和 Approval Queue。 | Vue / 内部低代码平台 |

实现建议：第一版采用“固定工作流 + 专业 Agent + 严格输出 Schema”，不要一开始实现复杂多 Agent 群聊。

## 3. MVP 目标与非目标

### 3.1 目标

| 编号 | 目标 | 验收方式 |
| --- | --- | --- |
| G1 | 创建应用并维护生命周期记录。 | 应用详情页可显示当前阶段、状态和最新运行。 |
| G2 | 从原始需求自动生成生命周期交付包。 | 一次 lifecycle_run 生成 PRD、技术方案、研发计划、测试计划、发布计划、评审汇总。 |
| G3 | 所有交付物版本化保存。 | artifacts 表和对象存储中存在版本、checksum、source_run_id。 |
| G4 | Tool Gateway 控制工具调用。 | R0/R1 自动执行；R3/R4 不直接执行。 |
| G5 | 人工审批闭环。 | Review Agent 可创建 approval；审批后状态变更并写 audit_event。 |
| G6 | 可观测、可评估、可审计。 | 每次 run 有 trace_id、agent_runs、tool_requests、eval_results、audit_events。 |

### 3.2 非目标

| 编号 | 非目标 | 原因 |
| --- | --- | --- |
| NG1 | 全自动写代码、merge、发布。 | 风险过高，且需要组织级权限治理。 |
| NG2 | 接入全部内部工具。 | MVP 先验证生命周期闭环。 |
| NG3 | 复杂动态 Agent 自治。 | 第一版需要可预测、可调试、可复现。 |
| NG4 | 完整 ALM 替代。 | 平台应作为 Agentic 控制平面，而不是替代所有既有工具。 |

## 4. MVP 用户旅程

### 4.1 产品/业务用户

1. 创建一个应用记录。
2. 粘贴应用想法、需求草稿或会议纪要。
3. 点击“生成生命周期交付包”。
4. 查看 PRD、技术方案、研发任务、测试计划、发布计划。
5. 查看 Review Agent 给出的风险和缺口。
6. 审批进入 Backlog，或退回补充需求。

### 4.2 研发负责人

1. 打开应用详情。
2. 查看 Architecture Artifact 和 Engineering Plan。
3. 检查 ADR、服务边界、API、数据模型和依赖。
4. 在审批页选择 approve/reject，并留下理由。
5. 审批通过后允许创建 Backlog Issue。

### 4.3 平台/安全负责人

1. 查看风险登记表。
2. 检查 Tool Gateway 是否阻断 R3/R4。
3. 查看 Agent Run trace 和 audit events。
4. 查看人工评分和采纳率。

## 5. 系统服务边界

| 服务 | 职责 | 第一版必须实现 | 第一版不实现 |
| --- | --- | --- | --- |
| web-console | UI 入口。 | 应用列表、应用详情、生命周期运行、Artifact Viewer、Approval Queue。 | 复杂 RBAC 管理、策略编辑器。 |
| lifecycle-api | 核心 HTTP API 和状态机。 | Application、LifecycleRun、Artifact、Approval、Risk API。 | 复杂跨租户计费。 |
| orchestrator-worker | 执行固定 MVP 工作流。 | PRD -> Architecture -> Engineering -> QA -> Release -> Review。 | 完全动态任务规划。 |
| agent-runtime | Agent 注册、调用、输出校验。 | 六个 MVP Agent、prompt contract、schema validation。 | 自学习 prompt 优化。 |
| artifact-service | 交付物版本化存储。 | Markdown/JSON artifact 写入、读取、checksum、版本。 | 富文本协作编辑。 |
| tool-gateway | 工具调用网关。 | R0-R4 策略、tool_request、approval link、audit。 | 大规模插件市场。 |
| eval-service | 评估和评分。 | 人工评分、schema checks、readiness score。 | 复杂自动 benchmark 平台。 |

## 6. 推荐仓库结构

机器可复制版本见 `repo_structure.txt`。

```text
agentic-lifecycle-platform/
├── apps/web-console/
├── services/lifecycle-api/
├── services/orchestrator-worker/
├── services/agent-runtime/
├── services/artifact-service/
├── services/tool-gateway/
├── services/eval-service/
├── packages/lifecycle-schemas/
├── packages/prompt-contracts/
├── packages/tool-contracts/
├── integrations/docs-reader/
├── integrations/git-reader/
├── integrations/issue-creator/
├── infra/
└── tests/
```

## 7. Runtime 架构

![MVP 工作流](mvp_workflow.png)

一次生命周期运行应形成以下记录链：

```text
lifecycle_run
  -> agent_run: prd_agent
      -> artifact: prd
  -> agent_run: architecture_agent
      -> artifact: architecture_design
  -> agent_run: engineering_agent
      -> artifact: engineering_plan
  -> agent_run: qa_agent
      -> artifact: test_plan
  -> agent_run: release_agent
      -> artifact: release_plan
  -> agent_run: review_agent
      -> artifact: review_summary
      -> risks
      -> approval
  -> optional tool_request: create_issue
  -> audit_events
  -> eval_results
```

### 7.1 固定工作流伪代码

```python
def run_mvp_lifecycle(application_id: str, input_text: str, requested_by: str):
    run = lifecycle_runs.create(application_id, input_text, requested_by)
    context = load_application_context(application_id)

    prd = run_agent('prd_agent', context, input_text)
    save_artifact(run, prd)
    validate_gate('prd_completeness', prd)

    architecture = run_agent('architecture_agent', context, prd)
    save_artifact(run, architecture)
    validate_gate('architecture_executability', architecture)

    engineering_plan = run_agent('engineering_agent', context, architecture)
    save_artifact(run, engineering_plan)

    test_plan = run_agent('qa_agent', context, prd, architecture, engineering_plan)
    save_artifact(run, test_plan)

    release_plan = run_agent('release_agent', context, architecture, test_plan)
    save_artifact(run, release_plan)

    review = run_agent('review_agent', context, prd, architecture, engineering_plan, test_plan, release_plan)
    save_artifact(run, review)
    risks = extract_and_register_risks(review)

    approval = create_approval_if_required(run, review, risks)
    lifecycle_runs.mark_waiting_approval(run.id, approval.id)
    return run
```

## 8. 生命周期状态机子集

MVP 只实现完整生命周期中的前半段，后续阶段保留枚举但不自动化。

| Phase | 触发条件 | 输出 | Gate | 下一阶段 |
| --- | --- | --- | --- | --- |
| idea | 创建应用或输入想法。 | raw_requirement | 输入完整性检查 | requirement |
| requirement | PRD Agent 完成。 | PRD Artifact | PRD completeness >= threshold | technical_design |
| technical_design | Architecture Agent 完成。 | Architecture Artifact, ADR | Architecture review gate | development_planning |
| development_planning | Engineering Agent 完成。 | Engineering Plan | Backlog readiness gate | testing_planning |
| testing_planning | QA Agent 完成。 | Test Plan | QA coverage gate | release_planning |
| release_planning | Release Agent 完成。 | Release Plan | Release readiness gate | approved_backlog |
| approved_backlog | Review Agent + 人工审批。 | Approval, optional Issue | Human approval | development |

## 9. 数据库设计

完整 DDL 见 `database_schema.sql`。MVP 只需要 9 张核心表：

| 表 | 用途 |
| --- | --- |
| applications | 应用主记录。 |
| lifecycle_records | 每个应用的当前生命周期状态。 |
| lifecycle_runs | 一次生命周期工作流运行。 |
| lifecycle_transitions | 阶段流转和 Gate 结果。 |
| agent_runs | 每个 Agent 的执行记录。 |
| artifacts | PRD、技术方案、测试计划等交付物元数据。 |
| risks | 风险登记。 |
| approvals | 人工审批。 |
| tool_requests | 工具调用请求、风险分级和执行记录。 |
| eval_results | 人工或自动评估结果。 |
| audit_events | 审计事件。 |

关键实现约束：

- 所有 artifact 必须关联 `application_id`，并尽量关联 `lifecycle_run_id` 和 `agent_run_id`。
- 所有 tool_request 必须有 `risk_level`。
- R3/R4 tool_request 在 MVP 中不得进入 executed 状态，除非未来版本显式开放。
- 所有审批决策必须产生 audit_event。
- lifecycle_run 的 `trace_id` 需要传递到 agent_runs 和日志。

## 10. API Contract

完整 OpenAPI 见 `openapi.yaml`。第一版必须实现以下 API：

| Method | Path | 用途 |
| --- | --- | --- |
| POST | `/applications` | 创建应用。 |
| GET | `/applications/{application_id}` | 查看应用详情和生命周期状态。 |
| POST | `/applications/{application_id}/lifecycle-runs` | 启动生命周期生成流程。 |
| GET | `/lifecycle-runs/{run_id}` | 查看运行状态、Agent Runs、Artifacts、Risks、Approvals。 |
| GET | `/applications/{application_id}/artifacts` | 查看应用交付物列表。 |
| GET | `/artifacts/{artifact_id}` | 查看交付物详情。 |
| GET | `/approvals` | 查看待审批项。 |
| POST | `/approvals/{approval_id}/approve` | 审批通过。 |
| POST | `/approvals/{approval_id}/reject` | 审批拒绝。 |
| GET | `/applications/{application_id}/risks` | 查看风险列表。 |
| GET | `/agent-runs/{agent_run_id}/trace` | 查看 Agent Run trace 摘要。 |

### 10.1 启动生命周期运行请求

```json
{
  "input_text": "我们希望做一个客户支持门户，帮助企业客户自助查询工单和知识库。",
  "input_refs": [],
  "workflow_name": "mvp_requirement_to_backlog"
}
```

### 10.2 生命周期运行返回

```json
{
  "id": "run_uuid",
  "application_id": "app_uuid",
  "workflow_name": "mvp_requirement_to_backlog",
  "status": "queued",
  "current_step": "prd_agent",
  "trace_id": "trace_xxx",
  "created_at": "2026-06-23T00:00:00Z"
}
```

## 11. Agent Runtime 设计

MVP 注册六个 Agent：

| Agent | 输入 | 输出 Artifact | Gate |
| --- | --- | --- | --- |
| PRD Agent | raw_requirement + application_context | prd | PRD 完整性。 |
| Architecture Agent | prd + context | architecture_design | 架构可执行性。 |
| Engineering Agent | architecture_design | engineering_plan | 任务可拆解性。 |
| QA Agent | prd + architecture + engineering_plan | test_plan | 测试覆盖度。 |
| Release Agent | architecture + test_plan | release_plan | 发布可控性。 |
| Review Agent | all artifacts | review_summary + risks + approval | Readiness score。 |

完整 prompt contract 见 `agent_prompt_contracts.yaml`。

### 11.1 Agent 输出统一结构

完整 schema 见 `artifact_schemas.yaml`。

```yaml
status: pass | warn | fail
lifecycle_phase: technical_design
artifact_type: architecture_design
title: Architecture Design v1
summary: concise summary
assumptions: []
decisions: []
risks: []
evidence: []
next_actions: []
requires_approval: true
```

### 11.2 Agent 执行规则

- Agent 输出必须通过 schema 校验后才能写入 Artifact Store。
- Agent 不允许声称已经执行外部系统写操作，除非存在 Tool Gateway 的执行记录。
- Agent 发现高风险动作时，只能创建 approval 或 risk，不得直接执行。
- Agent 应明确 assumptions 和 open questions，避免把未知事实当确定事实。
- Review Agent 应严格评估，不应默认通过。

## 12. Artifact Store 设计

### 12.1 Artifact 类型

| artifact_type | 生成 Agent | 格式 | 是否进入审批包 |
| --- | --- | --- | --- |
| prd | PRD Agent | Markdown + JSON metadata | 是 |
| architecture_design | Architecture Agent | Markdown + ADR blocks | 是 |
| engineering_plan | Engineering Agent | Markdown + backlog JSON | 是 |
| test_plan | QA Agent | Markdown + test cases JSON | 是 |
| release_plan | Release Agent | Markdown | 是 |
| review_summary | Review Agent | Markdown + risk JSON | 是 |

### 12.2 存储路径建议

```text
artifacts/{application_id}/{artifact_type}/v{version}/content.md
artifacts/{application_id}/{artifact_type}/v{version}/metadata.json
artifacts/{application_id}/{artifact_type}/v{version}/source.json
```

### 12.3 版本策略

- 同一 `application_id + artifact_type` 下 version 单调递增。
- 审批通过的 artifact 状态为 `approved`。
- 新版本生成后，旧草稿可标记为 `superseded`。
- 不允许覆盖已 approved 的内容，只能创建新版本。

## 13. Tool Gateway v0

完整策略见 `tool_gateway_policy.yaml`。

### 13.1 风险等级

| 等级 | 描述 | MVP 行为 |
| --- | --- | --- |
| R0 | 只读查询。 | 自动执行。 |
| R1 | 生成草稿或写内部 artifact。 | 自动执行。 |
| R2 | 低风险写入计划系统。 | 可自动执行或按策略审批。 |
| R3 | 工程资产写操作。 | 只创建审批，不自动执行。 |
| R4 | 生产、数据、权限、计费、删除、外部影响。 | 阻断或强制审批，不自动执行。 |

### 13.2 Connector v0

| Connector | 风险 | MVP 动作 |
| --- | --- | --- |
| docs_reader | R0 | 搜索/读取需求或规范文档。 |
| git_reader | R0 | 读取代码结构和文件。 |
| artifact_writer | R1 | 写入内部 artifact store。 |
| issue_creator | R2 | 创建 backlog issue 或 epic。 |
| approval_requester | R2 | 创建审批请求。 |

### 13.3 Tool Request 执行步骤

```text
Agent requests tool
  -> Tool Gateway receives ToolRequest
  -> validate input schema
  -> resolve risk level
  -> check user/app permissions
  -> if approval required: create Approval and pause
  -> if allowed: execute connector
  -> store result_ref
  -> write audit_event
  -> return structured result to Agent/Orchestrator
```

## 14. Gate、Guardrails 和审批

### 14.1 阶段 Gate

| Gate | 阻断条件 |
| --- | --- |
| prd_completeness | 缺目标用户、问题定义、验收标准或范围边界。 |
| architecture_executability | 缺服务边界、数据模型、API、权限或风险说明。 |
| qa_coverage | 未覆盖核心路径、异常路径、权限路径和集成路径。 |
| release_readiness | 缺灰度、监控、回滚或审批清单。 |
| review_readiness | 存在 critical 风险或高风险无缓解方案。 |

### 14.2 Guardrails

| 类型 | MVP 实现 |
| --- | --- |
| 输入 Guardrail | 检查输入是否为空、是否包含明显敏感数据、是否要求绕过审批。 |
| 输出 Guardrail | 检查 Agent 输出是否符合 schema、是否含未授权承诺、是否跳过风险。 |
| Tool Guardrail | 每个工具调用前检查 risk_level、参数 schema、权限和审批状态。 |
| Cost Guardrail | 限制单次 lifecycle_run 的最大 Agent 次数、最大 token 和最大重试次数。 |

### 14.3 审批规则

- Review Agent 输出 `requires_approval=true` 时创建 approval。
- 任何 high/critical 风险默认要求审批。
- R3/R4 工具请求默认要求审批，MVP 不直接执行。
- 审批通过后可以创建 Backlog Issue；审批拒绝后 lifecycle_run 进入 failed 或 cancelled。

## 15. Trace、Audit 和 Eval

### 15.1 Trace

每一次 lifecycle_run 必须生成 `trace_id`，并传递到：

```text
lifecycle_runs.trace_id
agent_runs.trace_id
structured logs
external tracing provider metadata
audit_events.event.trace_id
```

记录内容：

- Agent 名称、版本、模型、prompt_version。
- 工具调用名称、风险等级、审批状态。
- Artifact id、版本和 checksum。
- token、成本、耗时和错误。

### 15.2 Audit

必须写 audit_event 的动作：

- 创建应用。
- 启动 lifecycle_run。
- 生成 artifact。
- 创建 risk。
- 创建 approval。
- 审批 approve/reject。
- Tool Gateway 执行或阻断工具。

### 15.3 Eval

MVP 用人工评分 + 自动 schema check 即可。

| Metric | 评分方式 | 通过标准 |
| --- | --- | --- |
| PRD 完整性 | 人工 1-5 分 | >= 4 |
| 架构可执行性 | 人工 1-5 分 | >= 4 |
| 任务拆解可执行性 | 人工 1-5 分 | >= 4 |
| 测试覆盖度 | 人工 1-5 分 | >= 4 |
| 发布可控性 | 人工 1-5 分 | >= 4 |
| Schema 合规 | 自动 pass/fail | pass |
| 人工采纳率 | 统计 | 趋势提升 |

## 16. 安全和权限控制

MVP 最小安全控制：

- API 层鉴权：至少支持用户身份透传和 application-level ownership。
- Tool Gateway 权限：工具执行必须验证 actor、application_id、action、risk_level。
- 敏感数据处理：输入 Guardrail 检测明显 token、密钥、密码、个人敏感信息。
- Artifact 防篡改：checksum + version + audit_event。
- Prompt 注入防护：从外部文档读取的内容必须作为 untrusted context，不得覆盖系统规则。
- 输出处理：Agent 输出不得直接传入 shell、SQL、CI/CD 或生产系统。
- 高风险动作：R3/R4 必须审批或阻断。

## 17. 部署拓扑

### 17.1 本地开发

```text
web-console
lifecycle-api
orchestrator-worker
agent-runtime
tool-gateway
postgres
minio/localstack
redis
```

### 17.2 MVP 试点环境

```text
Kubernetes / ECS / VM 均可
  - web-console deployment
  - lifecycle-api deployment
  - orchestrator-worker worker deployment
  - tool-gateway deployment
  - PostgreSQL managed instance
  - S3 compatible object storage
  - centralized logging
```

### 17.3 环境划分

| 环境 | 用途 | 外部工具写权限 |
| --- | --- | --- |
| local | 开发和单测。 | 禁止真实写。 |
| dev | 联调。 | 仅测试项目。 |
| staging | 试点演示。 | 可创建测试 issue。 |
| production | 内部 MVP 使用。 | R3/R4 禁止自动执行。 |

## 18. Sprint 计划

完整 backlog 见 `sprint_backlog.md`。

| 阶段 | 周期 | 目标 |
| --- | --- | --- |
| Sprint 0 | 1 周 | 建仓、服务骨架、DB、本地环境、日志。 |
| Sprint 1 | 2 周 | Application、LifecycleRun、Artifact Store。 |
| Sprint 2 | 2 周 | Agent Registry、六个 Agent、固定工作流。 |
| Sprint 3 | 2 周 | Tool Gateway、Approval Queue。 |
| Sprint 4 | 2 周 | Eval、Risk Register、Review 页面。 |
| Sprint 5 | 2 周 | E2E 测试、硬化、试点文档。 |

总计约 11 周可完成一个可演示、可试点的 MVP。

## 19. 验收标准

MVP 验收时必须能演示以下场景：

1. 创建应用。
2. 输入应用想法。
3. 启动 lifecycle_run。
4. 自动生成六个 agent_run。
5. 自动生成六个 artifact。
6. Review Agent 生成风险和审批建议。
7. 审批队列出现待审批项。
8. 审批通过后创建 Backlog Issue 或导出生命周期交付包。
9. 审批拒绝后记录原因并停止流转。
10. 每一步都能在 audit_events 和 trace 中追踪。
11. R3/R4 工具请求不会被自动执行。
12. Artifact 输出不符合 schema 时工作流失败且不进入审批。

## 20. 开发风险与缓解

| 风险 | 严重度 | 缓解 |
| --- | --- | --- |
| Agent 输出质量不稳定 | high | 使用固定 prompt contract、schema validation、Review Agent、人工评分。 |
| 工具调用越权 | critical | Tool Gateway 强制 risk policy、RBAC、审批、审计。 |
| 生命周期状态错乱 | high | 所有阶段流转由 DB transaction 和 Gate 控制。 |
| Artifact 难以审计 | high | artifact version + checksum + source_run_id + audit_event。 |
| 过早做全自动 | critical | MVP 限制为交付物生成和审批闭环。 |
| Prompt 注入 | high | 外部文档标记为 untrusted context，工具调用前二次校验。 |
| 成本失控 | medium | lifecycle_run 级 token/cost/retry 限额。 |

## 21. ADR 初始记录

### ADR-001: MVP 采用固定工作流而不是完全动态多 Agent 自治

- 决策：第一版使用 PRD -> Architecture -> Engineering -> QA -> Release -> Review 的固定顺序。
- 原因：便于调试、审计、评估和演示；降低多 Agent 自由协作的不确定性。
- 后果：灵活性较低，但更适合 MVP。

### ADR-002: 所有写工具调用必须经过 Tool Gateway

- 决策：Agent 不直接访问外部工具。
- 原因：统一权限、审批、参数校验、审计和风险分级。
- 后果：增加一层实现成本，但显著降低安全风险。

### ADR-003: Artifact 独立版本化存储

- 决策：关系库存 metadata，对象存储存内容。
- 原因：Artifact 可能变大，且需要版本化、checksum、导出。
- 后果：需要处理 storage_uri 和一致性。

### ADR-004: MVP 只允许 R0/R1 自动执行，R2 受策略控制，R3/R4 不自动执行

- 决策：生产级或工程高风险动作在 MVP 阶段只能审批或阻断。
- 原因：避免过度自治和不可逆影响。
- 后果：自动化程度有限，但符合试点安全边界。

## 22. 参考基线

本实施规格对齐以下公开能力和治理基线，实际开发时应以团队最终选型和官方最新文档为准：

- OpenAI Agents SDK: https://openai.github.io/openai-agents-python/
- OpenAI Agents SDK Handoffs: https://openai.github.io/openai-agents-python/handoffs/
- OpenAI Agents SDK Guardrails: https://openai.github.io/openai-agents-python/guardrails/
- OpenAI Agents SDK Tracing: https://openai.github.io/openai-agents-python/tracing/
- LangGraph Workflows and Agents: https://docs.langchain.com/oss/python/langgraph/workflows-agents
- LangGraph Interrupts / HITL: https://docs.langchain.com/oss/python/langgraph/interrupts
- LangGraph Persistence: https://docs.langchain.com/oss/python/langgraph/persistence
- OWASP Top 10 for LLM Applications 2025: https://genai.owasp.org/llm-top-10/
- NIST AI 600-1 Generative AI Profile: https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf

## 23. 下一步

建议下一步进入 Sprint 0：

1. 确认技术栈和内部目标工具。
2. 建立 monorepo。
3. 应用 `database_schema.sql` 作为第一版 migration 的来源。
4. 用 `openapi.yaml` 生成或手写 API stub。
5. 把 `agent_prompt_contracts.yaml` 和 `artifact_schemas.yaml` 放入 versioned package。
6. 先用 mock connector 跑通端到端，再替换为真实工具连接器。
