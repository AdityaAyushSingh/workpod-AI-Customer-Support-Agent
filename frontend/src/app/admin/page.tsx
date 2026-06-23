"use client";

import Link from "next/link";

import { OutcomeBadge, StatusBadge } from "@/components/admin/Badges";
import { KpiCards } from "@/components/admin/KpiCards";
import { useOverview } from "@/hooks/useAdminData";
import { fmtMs, fmtTime } from "@/lib/utils";

export default function OverviewPage() {
  const { data, isLoading } = useOverview();
  if (isLoading || !data) return <p className="text-muted">Loading…</p>;

  return (
    <div className="space-y-6">
      <h1 className="text-xl font-semibold">Overview</h1>
      <KpiCards o={data} />
      <div className="card">
        <div className="label mb-2">Recent runs</div>
        <table className="w-full">
          <thead>
            <tr>
              <th className="th">Message</th>
              <th className="th">Status</th>
              <th className="th">Outcome</th>
              <th className="th">Identity</th>
              <th className="th">Flags</th>
              <th className="th">Duration</th>
              <th className="th">When</th>
            </tr>
          </thead>
          <tbody>
            {data.recent_runs.map((r) => (
              <tr key={r.id} className="hover:bg-panel2">
                <td className="td max-w-[280px] truncate">
                  <Link className="text-brand hover:underline" href={`/admin/conversations/${r.conversation_id}`}>
                    {r.user_message}
                  </Link>
                </td>
                <td className="td"><StatusBadge status={r.status} /></td>
                <td className="td"><OutcomeBadge outcome={r.outcome} /></td>
                <td className="td">{r.identity_verified ? "✓" : "—"}</td>
                <td className="td text-xs text-warn">{r.injection_flags.join(", ") || "—"}</td>
                <td className="td">{fmtMs(r.duration_ms)}</td>
                <td className="td text-xs text-muted">{fmtTime(r.started_at)}</td>
              </tr>
            ))}
            {data.recent_runs.length === 0 && (
              <tr><td className="td text-muted" colSpan={7}>No runs yet — try the customer chat.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
