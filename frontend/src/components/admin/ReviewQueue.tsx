"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { KarmaBadge, RiskBadge } from "@/components/admin/Badges";
import { Badge } from "@/components/ui/Badge";
import { useReviewQueue } from "@/hooks/useAdminData";
import { api, ApiError, getCsrf } from "@/lib/api-client";
import { fmtMoney } from "@/lib/utils";

/* eslint-disable @typescript-eslint/no-explicit-any */

export function ReviewQueue() {
  const { data, isLoading } = useReviewQueue();
  const qc = useQueryClient();
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState("");

  async function resolve(runId: string, decision: "APPROVE" | "DENY") {
    setBusy(runId);
    setError("");
    try {
      const csrf = await getCsrf();
      await api(`/api/admin/review/${runId}/resolve`, {
        method: "POST",
        headers: { "X-CSRF-Token": csrf },
        body: JSON.stringify({ decision, notes: "Resolved from dashboard" }),
      });
      await qc.invalidateQueries();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Failed to resolve");
    } finally {
      setBusy(null);
    }
  }

  if (isLoading || !data) return <p className="text-muted">Loading…</p>;

  return (
    <div className="space-y-3">
      {error && <p className="text-sm text-bad">{error}</p>}
      {data.length === 0 && <p className="text-muted">The review queue is empty. 🎉</p>}
      {data.map((item: any) => {
        const run = item.run;
        const order = run.order;
        return (
          <div key={item.review.id} className="card">
            <div className="flex items-start justify-between gap-4">
              <div className="space-y-1">
                <div className="flex items-center gap-2">
                  <Badge tone="warn">PENDING</Badge>
                  {item.customer && (
                    <span className="text-sm font-medium">
                      {item.customer.name} · {item.customer.customer_id} · {item.customer.tier}
                    </span>
                  )}
                </div>
                <p className="text-sm text-muted">&ldquo;{run.user_message}&rdquo;</p>
                <p className="text-sm">{item.review.reason}</p>
                <div className="flex flex-wrap items-center gap-2 pt-1">
                  {run.risk && <KarmaBadge band={run.risk.karma_band} />}
                  {run.risk && <RiskBadge band={run.risk.fraud_band} />}
                  {run.risk?.patterns?.map((p: string) => (
                    <Badge key={p} tone="warn">{p}</Badge>
                  ))}
                  {run.identity_verified ? (
                    <Badge tone="good">identity ✓</Badge>
                  ) : (
                    <Badge tone="bad">unverified</Badge>
                  )}
                </div>
                {order && (
                  <p className="text-xs text-muted">
                    Order {order.order_id} · {fmtMoney(order.order_value)}
                  </p>
                )}
              </div>
              <div className="flex shrink-0 gap-2">
                <button
                  className="btn-good"
                  disabled={busy === run.id || !order}
                  onClick={() => resolve(run.id, "APPROVE")}
                  title={order ? "" : "No verified order to approve"}
                >
                  Approve
                </button>
                <button
                  className="btn-bad"
                  disabled={busy === run.id}
                  onClick={() => resolve(run.id, "DENY")}
                >
                  Deny
                </button>
              </div>
            </div>
          </div>
        );
      })}
    </div>
  );
}
