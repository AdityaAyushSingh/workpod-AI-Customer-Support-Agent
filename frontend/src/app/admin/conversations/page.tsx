"use client";

import Link from "next/link";

import { OutcomeBadge, StatusBadge } from "@/components/admin/Badges";
import { useConversations } from "@/hooks/useAdminData";
import { fmtTime } from "@/lib/utils";

export default function ConversationsPage() {
  const { data, isLoading } = useConversations();
  if (isLoading || !data) return <p className="text-muted">Loading…</p>;

  return (
    <div className="space-y-4">
      <h1 className="text-xl font-semibold">Conversations</h1>
      <div className="card">
        <table className="w-full">
          <thead>
            <tr>
              <th className="th">Customer</th>
              <th className="th">Last message</th>
              <th className="th">Status</th>
              <th className="th">Latest outcome</th>
              <th className="th">Runs</th>
              <th className="th">Updated</th>
            </tr>
          </thead>
          <tbody>
            {data.map((c) => (
              <tr key={c.id} className="hover:bg-panel2">
                <td className="td">
                  <Link className="text-brand hover:underline" href={`/admin/conversations/${c.id}`}>
                    {c.customer || "Unknown"}
                  </Link>
                </td>
                <td className="td max-w-[320px] truncate text-muted">{c.last_message || "—"}</td>
                <td className="td"><StatusBadge status={c.status} /></td>
                <td className="td"><OutcomeBadge outcome={c.latest_outcome} /></td>
                <td className="td">{c.runs}</td>
                <td className="td text-xs text-muted">{fmtTime(c.updated_at)}</td>
              </tr>
            ))}
            {data.length === 0 && (
              <tr><td className="td text-muted" colSpan={6}>No conversations yet.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
