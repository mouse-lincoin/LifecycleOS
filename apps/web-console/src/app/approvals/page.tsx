"use client";

import { useCallback, useEffect, useState } from "react";

type Approval = {
  id: string;
  approval_type: string;
  risk_level: string;
  subject_type: string;
  status: string;
  requested_at: string;
};

type ApprovalDetail = Approval & {
  application_id: string;
  lifecycle_run_id?: string;
  request_payload: Record<string, unknown>;
  decision_reason?: string;
  lifecycle_run_status?: string;
  linked_tool_request?: {
    tool_name: string;
    action: string;
    status: string;
    risk_level: string;
    error_message?: string;
  };
};

const API = "/api";

export default function ApprovalsPage() {
  const [approvals, setApprovals] = useState<Approval[]>([]);
  const [selected, setSelected] = useState<ApprovalDetail | null>(null);
  const [reason, setReason] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadApprovals = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetch(`${API}/approvals?status=pending`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      setApprovals(data.items ?? []);
    } catch (e) {
      setError(e instanceof Error ? e.message : "load failed");
    } finally {
      setLoading(false);
    }
  }, []);

  const loadDetail = async (id: string) => {
    const res = await fetch(`${API}/approvals/${id}`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    setSelected(await res.json());
  };

  useEffect(() => {
    loadApprovals();
  }, [loadApprovals]);

  const decide = async (id: string, action: "approve" | "reject") => {
    const res = await fetch(`${API}/approvals/${id}/${action}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ reason, decided_by: "web-console-reviewer" }),
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    setSelected(null);
    setReason("");
    await loadApprovals();
  };

  return (
    <section>
      <h1>审批队列</h1>
      <p>Sprint 3：查看待审批项，approve / reject 并写入 audit event。</p>

      {loading && <p>加载中…</p>}
      {error && <p style={{ color: "#b91c1c" }}>{error}</p>}

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "1.5rem" }}>
        <div>
          <h2>待审批 ({approvals.length})</h2>
          <ul style={{ listStyle: "none", padding: 0 }}>
            {approvals.map((a) => (
              <li key={a.id} style={{ marginBottom: "0.5rem" }}>
                <button
                  type="button"
                  onClick={() => loadDetail(a.id)}
                  style={{
                    width: "100%",
                    textAlign: "left",
                    padding: "0.75rem",
                    border: "1px solid #dbe3f0",
                    borderRadius: "8px",
                    background: selected?.id === a.id ? "#e0e7ff" : "white",
                    cursor: "pointer",
                  }}
                >
                  <strong>{a.approval_type}</strong>
                  <div style={{ fontSize: "0.85rem", color: "#475569" }}>
                    {a.risk_level} · {a.subject_type} · {new Date(a.requested_at).toLocaleString()}
                  </div>
                </button>
              </li>
            ))}
          </ul>
        </div>

        <div>
          <h2>详情</h2>
          {!selected && <p style={{ color: "#64748b" }}>选择左侧审批项查看详情</p>}
          {selected && (
            <div style={{ background: "white", border: "1px solid #dbe3f0", borderRadius: "12px", padding: "1rem" }}>
              <p><strong>类型：</strong>{selected.approval_type}</p>
              <p><strong>风险：</strong>{selected.risk_level}</p>
              <p><strong>状态：</strong>{selected.status}</p>
              {selected.lifecycle_run_status && (
                <p><strong>Lifecycle Run：</strong>{selected.lifecycle_run_status}</p>
              )}
              {selected.linked_tool_request && (
                <p>
                  <strong>关联工具：</strong>
                  {selected.linked_tool_request.tool_name}.{selected.linked_tool_request.action}
                  ({selected.linked_tool_request.status})
                </p>
              )}
              <pre style={{ background: "#f8fafc", padding: "0.75rem", borderRadius: "8px", overflow: "auto" }}>
                {JSON.stringify(selected.request_payload, null, 2)}
              </pre>
              <label style={{ display: "block", marginTop: "1rem" }}>
                审批意见
                <textarea
                  value={reason}
                  onChange={(e) => setReason(e.target.value)}
                  rows={3}
                  style={{ width: "100%", marginTop: "0.25rem" }}
                />
              </label>
              <div style={{ display: "flex", gap: "0.5rem", marginTop: "1rem" }}>
                <button
                  type="button"
                  onClick={() => decide(selected.id, "approve")}
                  style={{ background: "#16a34a", color: "white", border: "none", padding: "0.5rem 1rem", borderRadius: "6px" }}
                >
                  通过
                </button>
                <button
                  type="button"
                  onClick={() => decide(selected.id, "reject")}
                  style={{ background: "#dc2626", color: "white", border: "none", padding: "0.5rem 1rem", borderRadius: "6px" }}
                >
                  拒绝
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
