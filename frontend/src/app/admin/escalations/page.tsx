"use client";

import Link from "next/link";

import { StatusBadge } from "@/components/admin/Badges";
import { Badge } from "@/components/ui/Badge";
import { useEscalations } from "@/hooks/useAdminData";
import { fmtTime } from "@/lib/utils";

/* eslint-disable @typescript-eslint/no-explicit-any */

export default function EscalationsPage() {
  const { data, isLoading } = useEscalations();
  if (isLoading || !data) return <p className="text-muted">Loading…</p>;

  return (
    <div className="space-y-4">
      <h1 className="text-xl font-semibold">Escalations</h1>
      <div className="space-y-2">
        {data.map((e: any) => (
          <div key={e.review.id} className="card">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Badge tone={e.review.status === "PENDING" ? "warn" : "good"}>{e.review.status}</Badge>
                {e.run && <StatusBadge status={e.run.status} />}
              </div>
              {e.run && (
                <Link className="text-xs text-brand hover:underline"
                  href={`/admin/conversations/${e.run.conversation_id}`}>
                  view trace →
                </Link>
              )}
            </div>
            <p className="mt-1 text-sm">{e.review.reason}</p>
            {e.run && <p className="mt-1 text-xs text-muted">&ldquo;{e.run.user_message}&rdquo;</p>}
            <p className="mt-1 text-[11px] text-muted">{fmtTime(e.review.created_at)}</p>
          </div>
        ))}
        {data.length === 0 && <p className="text-muted">No escalations.</p>}
      </div>
    </div>
  );
}
