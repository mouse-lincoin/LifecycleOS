# LifecycleOS Operator Guide

面向平台工程与 SRE，用于部署、运维和重置试点环境。

## 前置条件

- Python 3.12+
- PostgreSQL 15+（本地或 Docker）
- Node.js 18+（Web Console，可选）

## 快速启动（本地开发）

```bash
# 1. 安装依赖并迁移数据库
make install
make migrate

# 2. 启动 API（默认 http://localhost:8000）
make api

# 3. 另一终端：种子 Demo 应用
make seed

# 4. 可选：启动 Web Console
cd apps/web-console && npm install && npm run dev
# 访问 http://localhost:3000
```

## Docker Compose 部署

```bash
docker compose -f infra/docker-compose.yml up -d
```

服务：

| 服务 | 端口 | 说明 |
|------|------|------|
| postgres | 5432 | 数据库 `lifecycle_os`，用户/密码 `lifecycle` |
| minio | 9000/9001 | 对象存储（后续可接 Artifact） |
| lifecycle-api | 8000 | FastAPI 主服务 |

迁移在 API 容器启动时由 `dev-api.sh` 逻辑执行；本地开发请运行 `make migrate`。

## 环境变量

在仓库根目录创建 `.env`（可选）：

```env
DATABASE_URL=postgresql+asyncpg://lifecycle:lifecycle@localhost:5432/lifecycle_os
ARTIFACT_STORAGE_PATH=./data/artifacts
LOG_LEVEL=INFO
BLOCK_APPROVAL_ON_CRITICAL_RISK=true
```

`block_approval_on_critical_risk` 为 `true` 时，存在 open 的 high/critical 风险将阻断 lifecycle 审批。

## 种子数据

```bash
make seed              # 创建固定 slug 的 Demo 应用
make seed-start-run    # 创建应用并启动一次 lifecycle run（停在 waiting_approval）
```

固定 Demo 应用：

- **Slug:** `demo-customer-support-portal`
- **输入:** 客户支持门户需求（见 `tests/e2e/fixtures/demo_data.py`）

脚本幂等：已存在则跳过创建。

## 健康检查

```bash
curl http://localhost:8000/health
# {"status":"ok","service":"lifecycle-api","version":"0.1.0"}
```

## 试点验收

```bash
make api          # 终端 1
make pilot-check  # 终端 2：migrate + seed + sprint5 E2E
```

或分步：

```bash
make test
make e2e-sprint5
```

## 日志与追踪

- API 输出 JSON 结构化日志（`correlation_id` / `trace_id`）
- 每次 lifecycle run 带有 `trace_id`
- 审计事件写入 `audit_events` 表（审批、应用创建、工具执行等）

查询示例（PostgreSQL）：

```sql
SELECT event_type, actor_type, created_at
FROM audit_events
ORDER BY created_at DESC
LIMIT 20;
```

## 重置环境

```bash
# 仅重置数据库 schema
cd services/lifecycle-api && alembic downgrade base && alembic upgrade head

# Docker 全量重置
docker compose -f infra/docker-compose.yml down -v
docker compose -f infra/docker-compose.yml up -d
make migrate
make seed
```

## 常见问题

| 现象 | 处理 |
|------|------|
| `Address already in use :8000` | `pkill -f "uvicorn app.main:app"` 后重启 `make api` |
| E2E 返回 404 | API 未加载最新代码，重启 `make api` |
| 审批被阻断 409 | 检查 open high/critical 风险，或临时设置 `BLOCK_APPROVAL_ON_CRITICAL_RISK=false` |
| 迁移失败 | 确认 PostgreSQL 已启动且 `DATABASE_URL` 正确 |
