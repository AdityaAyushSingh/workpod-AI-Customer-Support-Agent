"use client";

import Link from "next/link";
import { useState } from "react";

import { OutcomeBadge } from "@/components/admin/Badges";
import { useDecisions } from "@/hooks/useAdminData";
import { cn, fmtMoney, fmtTime } from "@/lib/utils";

type Tab = "ALL" | "APPROVED" | "DENIED";

export default function DecisionsPage() {
  const { data, isLoading } = useDecisions();
  const [tab, setTab] = useState<Tab>("ALL");
  if (isLoading || !data) return <p className="text-muted">Loading…</p>;

  const rows = data.filter((d) => tab === "ALL" || d.outcome === tab);

  return (
    <div className="space-y-4">
      <h1 className="text-xl font-semibold">Decisions</h1>
      <div className="flex gap-2">
        {(["ALL", "APPROVED", "DENIED"] as Tab[]).map((t) => (
          <button
            key={t}
            onClick={() => setTab(t)}
            className={cn("btn-ghost text-sm", tab === t && "border-brand text-brand")}
          >
            {t}
          </button>
        ))}
      </div>
      <div className="card">
        <table className="w-full">
          <thead>
            <tr>
              <th className="th">Outcome</th>
              <th className="th">Order</th>
              <th className="th">Amount</th>
              <th className="th">Decided by</th>
              <th className="th">Reason</th>
              <th className="th">When</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((d) => (
              <tr key={d.run_id} className="hover:bg-panel2">
                <td className="td"><OutcomeBadge outcome={d.outcome} /></td>
                <td className="td font-mono text-xs">{d.order_id}</td>
                <td className="td font-mono">{fmtMoney(d.amount)}</td>
                <td className="td text-xs">{d.decided_by}</td>
                <td className="td max-w-[320px] truncate text-muted">
                  <Link className="hover:underline" href={`/admin/conversations/${d.conversation_id}`}>
                    {d.reason_summary}
                  </Link>
                </td>
                <td className="td text-xs text-muted">{fmtTime(d.created_at)}</td>
              </tr>
            ))}
            {rows.length === 0 && (
              <tr><td className="td text-muted" colSpan={6}>No decisions in this view.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
