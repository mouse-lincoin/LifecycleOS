"use client";

import { useCallback, useEffect, useState } from "react";

const API = "/api";

const METRICS = [
  { key: "prd_completeness", label: "PRD 完整性" },
  { key: "architecture_executability", label: "架构可执行性" },
  { key: "qa_coverage", label: "QA 覆盖率" },
  { key: "release_readiness", label: "发布就绪度" },
] as const;

type RunDetail = {
  id: string;
  application_id: string;
  status: string;
  readiness_score: number | null;
  eval_results: Array<{ metric_name: string; score: number }>;
  risks: Array<{ id: string; title: string; severity: string; status: string }>;
  approvals: Array<{ id: string; status: string }>;
};

type BlockingSummary = {
  blocking_count: number;
  blocks_approval: boolean;
  risks: Array<{ title: string; severity: string }>;
};

export default function ReviewPage() {
  const [runId, setRunId] = useState("");
  const [detail, setDetail] = useState<RunDetail | null>(null);
  const [blocking, setBlocking] = useState<BlockingSummary | null>(null);
  const [scores, setScores] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const loadRun = useCallback(async (id: string) => {
    setError(null);
    setMessage(null);
    const res = await fetch(`${API}/lifecycle-runs/${id}`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data: RunDetail = await res.json();
    setDetail(data);

    const blockRes = await fetch(
      `${API}/applications/${data.application_id}/risks/blocking?lifecycle_run_id=${id}`
    );
    if (blockRes.ok) {
      setBlocking(await blockRes.json());
    }
  }, []);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const q = params.get("run_id");
    if (q) {
      setRunId(q);
      loadRun(q).catch((e) => setError(e instanceof Error ? e.message : "load failed"));
    }
  }, [loadRun]);

  const submitScore = async (metric: string) => {
    if (!runId) return;
    const score = parseFloat(scores[metric] ?? "");
    if (Number.isNaN(score) || score < 0 || score > 1) {
      setError("分数须在 0.0 – 1.0 之间");
      return;
    }
    const res = await fetch(`${API}/lifecycle-runs/${runId}/evals`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ metric_name: metric, score, evaluator: "web-console-reviewer" }),
    });
    if (!res.ok) {
      setError(`提交失败: HTTP ${res.status}`);
      return;
    }
    setMessage(`已提交 ${metric}`);
    await loadRun(runId);
  };

  const approve = async () => {
    if (!detail?.approvals.length) return;
    const pending = detail.approvals.find((a) => a.status === "pending");
    if (!pending) {
      setError("无待审批项");
      return;
    }
    const res = await fetch(`${API}/approvals/${pending.id}/approve`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ reason: "review complete", decided_by: "web-console-reviewer" }),
    });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      setError(body.detail ?? `审批失败 HTTP ${res.status}`);
      return;
    }
    setMessage("审批已通过");
    await loadRun(runId);
  };

  return (
    <section>
      <h1>Review 评分</h1>
      <p>Sprint 4：人工评分、readiness score、阻断性风险检查。</p>

      <div style={{ display: "flex", gap: "0.5rem", marginBottom: "1rem" }}>
        <input
          value={runId}
          onChange={(e) => setRunId(e.target.value)}
          placeholder="Lifecycle Run ID"
          style={{ flex: 1, padding: "0.5rem" }}
        />
        <button type="button" onClick={() => loadRun(runId).catch((e) => setError(String(e)))}>
          加载
        </button>
      </div>

      {error && <p style={{ color: "#b91c1c" }}>{error}</p>}
      {message && <p style={{ color: "#15803d" }}>{message}</p>}

      {detail && (
        <div style={{ display: "grid", gap: "1.5rem", gridTemplateColumns: "1fr 1fr" }}>
          <div style={{ background: "white", border: "1px solid #dbe3f0", borderRadius: "12px", padding: "1rem" }}>
            <h2>Readiness</h2>
            <p>
              <strong>分数：</strong>
              {detail.readiness_score != null ? detail.readiness_score.toFixed(2) : "未评分"}
            </p>
            <p><strong>Run 状态：</strong>{detail.status}</p>
            {METRICS.map((m) => (
              <div key={m.key} style={{ marginBottom: "0.75rem" }}>
                <label>
                  {m.label}
                  <input
                    type="number"
                    min={0}
                    max={1}
                    step={0.1}
                    value={scores[m.key] ?? ""}
                    onChange={(e) => setScores((s) => ({ ...s, [m.key]: e.target.value }))}
                    style={{ marginLeft: "0.5rem", width: "4rem" }}
                  />
                </label>
                <button type="button" onClick={() => submitScore(m.key)} style={{ marginLeft: "0.5rem" }}>
                  提交
                </button>
              </div>
            ))}
            <button
              type="button"
              onClick={approve}
              disabled={blocking?.blocks_approval}
              style={{
                marginTop: "1rem",
                background: blocking?.blocks_approval ? "#94a3b8" : "#16a34a",
                color: "white",
                border: "none",
                padding: "0.5rem 1rem",
                borderRadius: "6px",
              }}
            >
              通过 Lifecycle 审批
            </button>
          </div>

          <div style={{ background: "white", border: "1px solid #dbe3f0", borderRadius: "12px", padding: "1rem" }}>
            <h2>阻断性风险</h2>
            {blocking?.blocks_approval ? (
              <p style={{ color: "#b91c1c" }}>
                存在 {blocking.blocking_count} 条 open high/critical 风险，审批已被阻断。
              </p>
            ) : (
              <p style={{ color: "#15803d" }}>无阻断性风险。</p>
            )}
            <ul>
              {detail.risks.map((r) => (
                <li key={r.id}>
                  [{r.severity}] {r.title} ({r.status})
                </li>
              ))}
            </ul>
          </div>
        </div>
      )}
    </section>
  );
}
