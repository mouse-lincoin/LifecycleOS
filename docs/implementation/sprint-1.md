# Sprint 1: Lifecycle Core

## Scope

- Application CRUD（create / read / list / patch）
- `lifecycle_records` 与 `lifecycle_runs` 持久化
- 固定 MVP 阶段流转（`lifecycle_transitions`）
- Artifact Store v0（本地文件系统、版本递增、checksum、metadata）

## New / updated APIs

| Method | Path | 说明 |
|--------|------|------|
| PATCH | `/applications/{id}` | 更新应用名称、描述、owners、status |
| GET | `/lifecycle/phases` | 返回 MVP 阶段顺序与 artifact 类型 |
| GET | `/applications/{id}/lifecycle-transitions` | 应用阶段流转历史 |
| GET | `/artifacts/{id}` | 返回 content + metadata（Artifact Store v0） |

`POST /applications/{id}/lifecycle-runs` 现在会：

1. 按固定顺序执行 6 个 mock agent 步骤
2. 写入 6 类 artifact（prd → review_summary）
3. 记录 `lifecycle_transitions` 并更新 `lifecycle_record.current_phase`
4. 创建 risk + approval，状态为 `waiting_approval`

## Verify

```bash
make install && make migrate
make test          # unit/integration
make api           # terminal 1
make e2e-sprint1   # terminal 2
```

## Storage layout

```text
data/artifacts/{application_id}/{artifact_type}/v{version}/content.md
data/artifacts/{application_id}/{artifact_type}/v{version}/metadata.json
```
