"use client";

import { Badge } from "@/components/ui/Badge";
import { useErrors } from "@/hooks/useAdminData";
import { fmtTime } from "@/lib/utils";

/* eslint-disable @typescript-eslint/no-explicit-any */

export default function ErrorsPage() {
  const { data, isLoading } = useErrors();
  if (isLoading || !data) return <p className="text-muted">Loading…</p>;

  return (
    <div className="space-y-4">
      <h1 className="text-xl font-semibold">Error monitoring</h1>
      <div className="card">
        <table className="w-full">
          <thead>
            <tr>
              <th className="th">Scope</th>
              <th className="th">Message</th>
              <th className="th">Retryable</th>
              <th className="th">When</th>
            </tr>
          </thead>
          <tbody>
            {data.map((e: any) => (
              <tr key={e.id} className="hover:bg-panel2">
                <td className="td"><Badge tone="bad">{e.scope}</Badge></td>
                <td className="td">{e.message}</td>
                <td className="td">{e.retryable ? "yes" : "no"}</td>
                <td className="td text-xs text-muted">{fmtTime(e.created_at)}</td>
              </tr>
            ))}
            {data.length === 0 && (
              <tr><td className="td text-muted" colSpan={4}>No errors recorded. ✅</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
