# LifecycleOS Developer Guide

面向后端、Agent 与平台工程师，说明 monorepo 结构与扩展方式。

## 仓库结构

```
services/lifecycle-api/       # FastAPI 主 API
services/agent-runtime/       # Agent Registry、Validator、MockExecutor
services/orchestrator-worker/ # MvpOrchestrator 固定工作流
packages/lifecycle-schemas/   # CommonAgentOutput Pydantic 模型
packages/prompt-contracts/    # agent_prompt_contracts.yaml
packages/tool-contracts/      # tool_gateway_policy.yaml
integrations/mock_connectors/ # docs_reader、artifact_writer、ci_deployer 等
apps/web-console/             # Next.js 控制台
tests/integration/            # 快速单元/集成测试（无需 live API）
tests/e2e/                    # httpx 端到端脚本（需 make api）
```

## 本地开发

```bash
make install && make migrate
make api                    # :8000
make test                   # pytest tests/integration
make e2e-sprint5            # 需 API 运行中
```

## 添加或修改 Agent

1. 编辑 `packages/prompt-contracts/agent_prompt_contracts.yaml`（同步根目录副本）
2. 在 `services/agent-runtime/agent_runtime/registry.py` 中确保能加载新契约
3. 在 `services/lifecycle-api/app/domain/phase_machine.py` 中更新 `MVP_PHASE_TRANSITIONS`（若改工作流顺序）
4. 运行 `make test` 与相关 E2E

## Agent 输出契约

所有 Agent 输出必须符合 `packages/lifecycle-schemas/lifecycle_schemas/models.py` 中的 `CommonAgentOutput`：

- `status`: `pass` | `fail` | `needs_review`
- `risks[]`: severity、type、title、mitigation
- `next_actions[]`: action、owner、priority

校验器：`AgentOutputValidator`（`services/agent-runtime/agent_runtime/validator.py`）

## Mock 测试标记

在 `input_text` 中嵌入以下标记（仅 Mock 环境）：

| 标记 | 效果 |
|------|------|
| `__FORCE_AGENT_FAIL__` | PRD Agent 输出超长 summary，schema 校验失败，run 在第一步失败 |
| `__HIGH_RISK__` | 所有 Agent 产出 high 严重性风险，阻断 lifecycle 审批 |

实现：`services/agent-runtime/agent_runtime/mock_executor.py`

## Tool Gateway

策略文件：`packages/tool-contracts/tool_gateway_policy.yaml`

| 级别 | 行为 |
|------|------|
| R0/R1 | 自动执行 |
| R2 | 策略控制 |
| R3 | 需审批后执行 |
| R4 | 审批后仍阻断 |

添加连接器：

1. 在 `integrations/mock_connectors/` 实现 handler
2. 在 `tool_gateway_policy.yaml` 注册 connector、risk_level、allowed_actions
3. 在 `app/services/tool_schemas.py` 添加参数 schema

## 数据库迁移

源 DDL：`database_schema.sql`  
Alembic：`services/lifecycle-api/alembic/versions/001_initial_schema.py`

```bash
make migrate
# 或
cd services/lifecycle-api && alembic revision --autogenerate -m "description"
```

PostgreSQL ENUM 需在 `app/models/types.py` 中映射。

## API 扩展

- 路由：`services/lifecycle-api/app/api/routes.py`
- Schema：`services/lifecycle-api/app/schemas/__init__.py`
- 服务层：`services/lifecycle-api/app/services/`

新增端点后更新根目录 `openapi.yaml`（契约源）。

## 测试策略

| 类型 | 目录 | 运行方式 |
|------|------|----------|
| 集成/单元 | `tests/integration/` | `make test` |
| E2E | `tests/e2e/` | API 运行中 + `make e2e-sprintN` |
| 试点验收 | `tests/e2e/sprint5_workflow.py` | `make e2e-sprint5` |

共享 Demo 常量：`tests/e2e/fixtures/demo_data.py`

## Sprint 实现文档

各 Sprint 交付说明见 `docs/implementation/sprint-{0..5}.md`。

## MVP 验收标准

实现规格 §19 共 12 条，`sprint5_workflow.py` 覆盖主要场景：

1. 创建应用 → 2. 输入想法 → 3. 启动 run → 4–5. 六个 agent/artifact → 6–7. 风险与审批队列 → 8. 通过后创建 Issue → 9. 拒绝停止流转 → 10. trace 可追踪 → 11. R3 不自动执行 → 12. schema 失败不进审批
