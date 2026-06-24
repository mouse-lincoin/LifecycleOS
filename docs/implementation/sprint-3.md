# Sprint 3: Tool Gateway & Approval Queue

## Scope

- Tool request Pydantic schema validation
- R0/R1 自动执行；R3 创建审批后可执行；R4 审批后仍阻断（MVP）
- Mock connectors：`ci_deployer` (R3)、`production_ops` (R4)
- Approval 详情 API + 审批后副作用（lifecycle review → issue_creator）
- Web Console 审批队列 UI

## APIs

| Method | Path | 说明 |
|--------|------|------|
| POST | `/tool-requests` | 提交工具调用（经 Tool Gateway） |
| GET | `/tool-requests` | 列表（可按 application_id / lifecycle_run_id 过滤） |
| GET | `/tool-requests/{id}` | 工具请求详情 |
| GET | `/approvals/{id}` | 审批详情（含 linked tool request） |

## Risk behavior (MVP)

| Level | 行为 |
|-------|------|
| R0/R1 | 校验通过后自动执行 |
| R2 | 按策略自动执行 |
| R3 | 创建 approval，`waiting_approval`；审批通过后执行 |
| R4 | 创建 approval；**审批通过后仍 failed（MVP 阻断）** |

## Verify

```bash
make install && make test
make api && make e2e-sprint3
```

Web Console（可选）：

```bash
cd apps/web-console && npm install && npm run dev
# http://localhost:3000/approvals
```
