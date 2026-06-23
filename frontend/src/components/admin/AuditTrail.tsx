"use client";

import { useState } from "react";

import { Badge } from "@/components/ui/Badge";
import { useAudit } from "@/hooks/useAdminData";
import { api } from "@/lib/api-client";
import { fmtTime } from "@/lib/utils";

/* eslint-disable @typescript-eslint/no-explicit-any */

export function AuditTrail() {
  const { data, isLoading } = useAudit();
  const [result, setResult] = useState<any>(null);
  const [busy, setBusy] = useState(false);

  async function verify() {
    setBusy(true);
    try {
      setResult(await api("/api/admin/audit/verify", { method: "POST" }));
    } finally {
      setBusy(false);
    }
  }

  if (isLoading || !data) return <p className="text-muted">Loading…</p>;

  return (
    <div className="card">
      <div className="mb-3 flex items-center justify-between">
        <div className="label">Tamper-evident audit chain · {data.length} entries</div>
        <div className="flex items-center gap-2">
          {result && (
            <Badge tone={result.valid ? "good" : "bad"}>
              {result.valid ? "chain intact ✓" : `broken at #${result.broken_at}`}
            </Badge>
          )}
          <button className="btn-ghost text-sm" onClick={verify} disabled={busy}>
            {busy ? "Verifying…" : "Verify integrity"}
          </button>
        </div>
      </div>
      <table className="w-full">
        <thead>
          <tr>
            <th className="th">#</th>
            <th className="th">Event</th>
            <th className="th">Actor</th>
            <th className="th">Hash</th>
            <th className="th">When</th>
          </tr>
        </thead>
        <tbody>
          {data.map((a: any, i: number) => (
            <tr key={a.id} className="hover:bg-panel2">
              <td className="td">{i}</td>
              <td className="td"><Badge tone="brand">{a.event}</Badge></td>
              <td className="td text-xs">{a.actor}</td>
              <td className="td font-mono text-[11px] text-muted">{a.hash.slice(0, 16)}…</td>
              <td className="td text-xs text-muted">{fmtTime(a.created_at)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
