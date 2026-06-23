"use client";

import { Badge } from "@/components/ui/Badge";
import { useSecurity } from "@/hooks/useAdminData";
import { fmtTime } from "@/lib/utils";

/* eslint-disable @typescript-eslint/no-explicit-any */

function Feed({ title, rows, tone }: { title: string; rows: any[]; tone: "bad" | "warn" }) {
  return (
    <div className="card">
      <div className="label mb-2">{title} · {rows?.length || 0}</div>
      {(!rows || rows.length === 0) && <p className="text-sm text-muted">None.</p>}
      <div className="space-y-1">
        {rows?.slice().reverse().map((r) => (
          <div key={r.id} className="flex items-center justify-between text-xs">
            <span className="text-ink/90">
              {JSON.stringify(r.payload).slice(0, 70)}
            </span>
            <span className="text-muted">{fmtTime(r.created_at)}</span>
          </div>
        ))}
      </div>
      {rows?.length > 0 && <Badge tone={tone} className="mt-2">all blocked</Badge>}
    </div>
  );
}

export function SecurityPanel() {
  const { data, isLoading } = useSecurity();
  if (isLoading || !data) return <p className="text-muted">Loading…</p>;

  const c = data.counts;
  return (
    <div className="space-y-3">
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        {[
          ["Injections blocked", c.injection_blocked],
          ["Identity failures", c.identity_mismatch],
          ["Login failures", c.login_failed],
          ["Audit entries", c.audit_entries],
        ].map(([label, n]) => (
          <div key={label} className="card">
            <div className="label">{label}</div>
            <div className="mt-1 text-2xl font-semibold">{n as number}</div>
          </div>
        ))}
      </div>
      <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
        <Feed title="Prompt-injection attempts" rows={data.injection_attempts} tone="bad" />
        <Feed title="Failed identity verifications" rows={data.identity_failures} tone="warn" />
        <Feed title="Failed admin logins" rows={data.login_failures} tone="warn" />
      </div>
    </div>
  );
}
