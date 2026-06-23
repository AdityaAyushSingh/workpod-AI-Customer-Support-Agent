"use client";

import { KarmaBadge, RiskBadge } from "@/components/admin/Badges";
import { KarmaGauge } from "@/components/admin/KarmaGauge";
import { Badge } from "@/components/ui/Badge";
import { useFraudOverview } from "@/hooks/useAdminData";

/* eslint-disable @typescript-eslint/no-explicit-any */

function Distribution({ title, data }: { title: string; data: Record<string, number> }) {
  const entries = Object.entries(data || {});
  return (
    <div className="card">
      <div className="label mb-2">{title}</div>
      {entries.length === 0 && <p className="text-sm text-muted">No data yet.</p>}
      <div className="space-y-1">
        {entries.map(([k, v]) => (
          <div key={k} className="flex items-center justify-between text-sm">
            <span>{k}</span>
            <span className="font-mono">{v}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

export function FraudPanel() {
  const { data, isLoading } = useFraudOverview();
  if (isLoading || !data) return <p className="text-muted">Loading…</p>;

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
        <Distribution title="Karma bands (assessed)" data={data.karma_bands} />
        <Distribution title="Fraud bands (assessed)" data={data.fraud_bands} />
        <div className="card">
          <div className="label mb-2">Top flagged patterns</div>
          {data.top_patterns?.length === 0 && <p className="text-sm text-muted">None yet.</p>}
          <div className="flex flex-wrap gap-1">
            {data.top_patterns?.map(([p, n]: [string, number]) => (
              <Badge key={p} tone="warn">{p} · {n}</Badge>
            ))}
          </div>
        </div>
      </div>

      <div className="card">
        <div className="label mb-2">Recent high-risk requests</div>
        {data.recent_high_risk?.length === 0 && (
          <p className="text-sm text-muted">No high-risk requests recorded.</p>
        )}
        <div className="space-y-2">
          {data.recent_high_risk?.map((r: any) => (
            <div key={r.run_id} className="flex items-center justify-between border-t border-border/60 pt-2 text-sm">
              <span className="text-muted">{r.rationale}</span>
              <div className="flex gap-1">
                <KarmaBadge band={r.karma_band} />
                <RiskBadge band={r.fraud_band} />
              </div>
            </div>
          ))}
        </div>
      </div>

      <div className="card">
        <div className="label mb-2">Customer trust snapshot</div>
        <table className="w-full">
          <thead>
            <tr>
              <th className="th">Customer</th>
              <th className="th">Tier</th>
              <th className="th">Status</th>
              <th className="th w-48">Karma</th>
              <th className="th">Band</th>
            </tr>
          </thead>
          <tbody>
            {data.customer_karma?.map((c: any) => (
              <tr key={c.customer_id} className="hover:bg-panel2">
                <td className="td">{c.name} <span className="text-muted">· {c.customer_id}</span></td>
                <td className="td">{c.tier}</td>
                <td className="td text-xs">{c.account_status}</td>
                <td className="td"><KarmaGauge score={c.karma_score} /></td>
                <td className="td"><KarmaBadge band={c.karma_band} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
