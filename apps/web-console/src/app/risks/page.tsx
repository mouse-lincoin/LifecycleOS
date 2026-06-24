"use client";

import { useCallback, useEffect, useState } from "react";

const API = "/api";

type Risk = {
  id: string;
  title: string;
  severity: string;
  status: string;
  risk_type: string;
  description: string;
  mitigation?: string;
};

type Application = { id: string; slug: string; name: string };

export default function RisksPage() {
  const [apps, setApps] = useState<Application[]>([]);
  const [appId, setAppId] = useState("");
  const [risks, setRisks] = useState<Risk[]>([]);
  const [severity, setSeverity] = useState("");
  const [status, setStatus] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadApps = useCallback(async () => {
    const res = await fetch(`${API}/applications`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    setApps(data.items ?? []);
    if (data.items?.length && !appId) {
      setAppId(data.items[0].id);
    }
  }, [appId]);

  const loadRisks = useCallback(async () => {
    if (!appId) return;
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams();
      if (severity) params.set("severity", severity);
      if (status) params.set("status", status);
      const qs = params.toString();
      const res = await fetch(`${API}/applications/${appId}/risks${qs ? `?${qs}` : ""}`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      setRisks(data.items ?? []);
    } catch (e) {
      setError(e instanceof Error ? e.message : "load failed");
    } finally {
      setLoading(false);
    }
  }, [appId, severity, status]);

  useEffect(() => {
    loadApps().catch((e) => setError(String(e)));
  }, [loadApps]);

  useEffect(() => {
    loadRisks();
  }, [loadRisks]);

  const severityColor = (s: string) => {
    if (s === "critical") return "#7f1d1d";
    if (s === "high") return "#b91c1c";
    if (s === "medium") return "#b45309";
    return "#475569";
  };

  return (
    <section>
      <h1>风险登记</h1>
      <p>Sprint 4：按 severity / status 筛选应用风险。</p>

      <div style={{ display: "flex", gap: "0.75rem", marginBottom: "1rem", flexWrap: "wrap" }}>
        <select value={appId} onChange={(e) => setAppId(e.target.value)}>
          {apps.map((a) => (
            <option key={a.id} value={a.id}>
              {a.name} ({a.slug})
            </option>
          ))}
        </select>
        <select value={severity} onChange={(e) => setSeverity(e.target.value)}>
          <option value="">全部 severity</option>
          {["low", "medium", "high", "critical"].map((s) => (
            <option key={s} value={s}>{s}</option>
          ))}
        </select>
        <select value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="">全部 status</option>
          {["open", "mitigating", "accepted", "resolved", "rejected"].map((s) => (
            <option key={s} value={s}>{s}</option>
          ))}
        </select>
        <button type="button" onClick={loadRisks}>刷新</button>
      </div>

      {loading && <p>加载中…</p>}
      {error && <p style={{ color: "#b91c1c" }}>{error}</p>}

      <div style={{ display: "grid", gap: "0.75rem" }}>
        {risks.map((r) => (
          <article
            key={r.id}
            style={{
              background: "white",
              border: "1px solid #dbe3f0",
              borderRadius: "12px",
              padding: "1rem",
            }}
          >
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <strong>{r.title}</strong>
              <span style={{ color: severityColor(r.severity), fontWeight: 600 }}>{r.severity}</span>
            </div>
            <p style={{ margin: "0.5rem 0", color: "#475569" }}>{r.description}</p>
            <div style={{ fontSize: "0.85rem", color: "#64748b" }}>
              {r.risk_type} · {r.status}
              {r.mitigation && ` · 缓解: ${r.mitigation}`}
            </div>
          </article>
        ))}
        {!loading && risks.length === 0 && <p style={{ color: "#64748b" }}>暂无风险记录</p>}
      </div>
    </section>
  );
}
