# Sprint 2: Agent Runtime & Orchestrator

## Scope

- Agent Registry（6 个 MVP Agent，从 `agent_prompt_contracts.yaml` 加载）
- `CommonAgentOutput` Pydantic 模型（`packages/lifecycle-schemas`）
- Schema 校验：失败 → `agent_run.failed`，不晋升 artifact
- `MvpOrchestrator`（`services/orchestrator-worker`）固定六步工作流
- 工作流在 schema 失败或 `status=fail` 时立即停止

## New APIs

| Method | Path | 说明 |
|--------|------|------|
| GET | `/agents` | 列出注册的 6 个 Agent |
| GET | `/agents/{name}` | Agent 契约详情（含 prompt 预览） |

## Failure testing

在 `input_text` 中加入 `__FORCE_AGENT_FAIL__` 可触发 PRD Agent schema 校验失败，验证：

- `lifecycle_run.status = failed`
- 第一个 `agent_run.status = failed`
- **零** artifact 被写入

## Verify

```bash
make install
make test
make api
make e2e-sprint2
```
