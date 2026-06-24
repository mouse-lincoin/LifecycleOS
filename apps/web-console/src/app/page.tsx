import Link from "next/link";

const sections = [
  { href: "/", title: "应用列表", description: "查看与创建应用（占位）" },
  { href: "/lifecycle/demo", title: "生命周期详情", description: "运行状态、Agent Runs、Artifacts（占位）" },
  { href: "/artifacts", title: "Artifact Viewer", description: "交付物浏览（占位）" },
  { href: "/approvals", title: "审批队列", description: "待审批项与工具审批" },
  { href: "/review", title: "Review 评分", description: "人工评分与 readiness score" },
  { href: "/risks", title: "风险登记", description: "按 severity/status 查看风险" },
];

export default function HomePage() {
  return (
    <div>
      <h1>LifecycleOS Web Console</h1>
      <p>Sprint 4 前端：Review 评分、风险登记、审批队列。</p>
      <div style={{ display: "grid", gap: "1rem", gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))" }}>
        {sections.map((section) => (
          <Link
            key={section.href}
            href={section.href}
            style={{
              background: "white",
              border: "1px solid #dbe3f0",
              borderRadius: "12px",
              padding: "1rem",
              textDecoration: "none",
              color: "inherit",
            }}
          >
            <h3 style={{ marginTop: 0 }}>{section.title}</h3>
            <p style={{ marginBottom: 0, color: "#475569" }}>{section.description}</p>
          </Link>
        ))}
      </div>
    </div>
  );
}
