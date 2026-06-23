"use client";

import Link from "next/link";
import { use } from "react";

import { TraceTimeline } from "@/components/admin/TraceTimeline";
import { useConversation } from "@/hooks/useAdminData";

/* eslint-disable @typescript-eslint/no-explicit-any */

export default function ConversationDetail({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const { data, isLoading } = useConversation(id);
  if (isLoading || !data) return <p className="text-muted">Loading…</p>;

  return (
    <div className="space-y-4">
      <Link href="/admin/conversations" className="text-sm text-brand hover:underline">
        ← All conversations
      </Link>
      <h1 className="text-xl font-semibold">
        {data.customer ? data.customer.name : "Conversation"}{" "}
        {data.customer && (
          <span className="text-sm font-normal text-muted">
            · {data.customer.customer_id} · {data.customer.tier}
          </span>
        )}
      </h1>

      <div className="card space-y-2">
        <div className="label">Messages</div>
        {data.messages.map((m: any) => (
          <div key={m.id} className="text-sm">
            <span className={m.role === "user" ? "text-brand" : "text-good"}>{m.role}:</span>{" "}
            <span className="text-ink/90">{m.content}</span>
          </div>
        ))}
      </div>

      {data.runs.map((run: any) => (
        <TraceTimeline key={run.id} run={run} />
      ))}
    </div>
  );
}
