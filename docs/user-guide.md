# LifecycleOS User Guide

面向产品、业务与研发负责人，说明如何使用 Web Console 完成生命周期交付包评审。

## 你能做什么

1. 创建应用并输入需求想法
2. 一键生成 PRD、架构、研发计划、测试计划、发布计划与评审汇总
3. 查看交付物内容与风险
4. 人工评分（readiness）
5. 审批通过（创建 Backlog Issue）或拒绝（退回补充）

## 启动试点环境

请平台同事完成部署后，你会获得：

- **Web Console:** http://localhost:3000（或内网地址）
- **Demo 应用:** `demo-customer-support-portal`（运营同学可运行 `make seed` 预置）

## 典型工作流

### 1. 创建应用（或通过 API）

产品同学生成应用记录，填写名称与描述。试点 Demo 应用已预置，可直接使用。

### 2. 生成生命周期交付包

在 API 或后续应用详情页发起 lifecycle run，粘贴需求，例如：

> 我们希望做一个客户支持门户，帮助企业客户自助查询工单和知识库。

系统将依次运行 6 个 Agent，生成 6 份交付物，最后停在 **待审批** 状态。

### 3. 查看交付物

打开 **Artifact Viewer**（`/artifacts`）或通过 lifecycle run 详情查看：

- PRD
- 架构方案
- 研发计划
- 测试计划
- 发布计划
- 评审汇总

每份交付物包含 Markdown 正文与结构化 JSON 元数据。

### 4. 评审与评分

打开 **Review 评分**（`/review`）：

1. 输入 Lifecycle Run ID（或从 URL 参数 `?run_id=...` 进入）
2. 对四项指标打分（0.0–1.0）：
   - PRD 完整性
   - 架构可执行性
   - QA 覆盖率
   - 发布就绪度
3. 查看 **Readiness Score**（四项均值）

### 5. 查看风险

打开 **风险登记**（`/risks`）：

- 按应用筛选
- 按 severity（low / medium / high / critical）和 status 过滤
- **open** 的 **high/critical** 风险会阻断 lifecycle 审批（默认开启）

在 Review 页也会显示阻断性风险警告。

### 6. 审批

打开 **审批队列**（`/approvals`）：

| 操作 | 结果 |
|------|------|
| **通过** | Lifecycle run 变为 succeeded；系统自动创建 Backlog Issue |
| **拒绝** | 需填写理由；run 变为 failed，流程停止 |

若存在未解决的 high/critical 风险，通过按钮将被禁用或 API 返回 409。

### 7. 工具相关审批

部分高风险工具（如 staging 部署）会单独出现在审批队列：

- R3 工具：审批后执行
- R4 工具（如生产发布）：即使审批也通过不了——MVP 阶段故意阻断

## 控制台页面一览

| 路径 | 用途 |
|------|------|
| `/` | 导航首页 |
| `/approvals` | 待审批队列 |
| `/review` | 评分 + readiness + 阻断风险 |
| `/risks` | 风险登记表 |
| `/artifacts` | 交付物浏览 |
| `/lifecycle/demo` | 生命周期演示（占位） |

## 审批决策建议

**通过前检查：**

- [ ] 六项交付物是否齐全、可读
- [ ] Readiness 四项是否已评分且达标
- [ ] 无未接受的 high/critical 风险
- [ ] Review Agent 指出的缺口已处理或接受

**拒绝时：**

- 在审批意见中写明具体缺口（如 PRD 缺验收标准）
- 拒绝后需重新发起 lifecycle run

## 获取帮助

- 运营部署问题：见 `docs/runbooks/operator-guide.md`
- 工程扩展问题：见 `docs/implementation/developer-guide.md`
- MVP 范围与验收：见根目录 `agentic_application_lifecycle_mvp_implementation_spec.md`
