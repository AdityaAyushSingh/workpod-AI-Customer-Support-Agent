import { KarmaBadge, OutcomeBadge, RiskBadge, StatusBadge } from "@/components/admin/Badges";
import { KarmaGauge } from "@/components/admin/KarmaGauge";
import { Badge } from "@/components/ui/Badge";
import { fmtMoney, fmtMs } from "@/lib/utils";

/* eslint-disable @typescript-eslint/no-explicit-any */

function Step({ title, children }: { title: string; children?: React.ReactNode }) {
  return (
    <div className="relative pl-6">
      <span className="absolute left-0 top-1.5 h-2.5 w-2.5 rounded-full bg-brand" />
      <div className="border-l border-border pb-4 pl-4 -ml-[5px]">
        <div className="text-sm font-medium">{title}</div>
        {children && <div className="mt-1.5">{children}</div>}
      </div>
    </div>
  );
}

export function TraceTimeline({ run }: { run: any }) {
  return (
    <div className="card">
      <div className="mb-3 flex items-center justify-between">
        <div className="label">Run trace · {fmtMs(run.duration_ms)}</div>
        <div className="flex gap-2">
          <StatusBadge status={run.status} />
          {run.identity_verified ? <Badge tone="good">identity ✓</Badge> : <Badge tone="warn">unverified</Badge>}
          {run.injection_flags?.map((f: string) => <Badge key={f} tone="bad">{f}</Badge>)}
        </div>
      </div>

      <div className="space-y-0">
        <Step title="Customer message">
          <p className="text-sm text-muted">{run.user_message}</p>
        </Step>

        {run.thought_summary && (
          <Step title="Thought summary">
            <p className="text-sm text-muted">{run.thought_summary}</p>
          </Step>
        )}

        {run.tools?.map((t: any) => (
          <Step key={t.id} title={`tool · ${t.name}`}>
            <div className="flex items-center gap-2 text-xs">
              <Badge tone={t.status === "SUCCESS" ? "good" : "bad"}>{t.status}</Badge>
              <span className="text-muted">{fmtMs(t.duration_ms)} · {t.attempts} attempt(s)</span>
            </div>
            {t.output && (
              <pre className="mt-1 max-h-32 overflow-auto rounded bg-panel2 p-2 text-[11px] text-muted">
                {JSON.stringify(t.output, null, 1)}
              </pre>
            )}
          </Step>
        ))}

        {run.risk && (
          <Step title="Risk profile">
            <div className="max-w-xs space-y-2">
              <KarmaGauge score={run.risk.karma_score} />
              <div className="flex flex-wrap gap-1">
                <KarmaBadge band={run.risk.karma_band} />
                <RiskBadge band={run.risk.fraud_band} />
                {run.risk.patterns?.map((p: string) => <Badge key={p} tone="warn">{p}</Badge>)}
              </div>
              <p className="text-xs text-muted">{run.risk.rationale}</p>
            </div>
          </Step>
        )}

        {run.policy && (
          <Step title="Policy evaluation">
            <div className="flex flex-wrap gap-1 text-xs">
              <Badge tone={run.policy.passed ? "good" : "bad"}>
                {run.policy.passed ? "passed" : "failed"}
              </Badge>
              {run.policy.failed_rules?.map((r: string) => <Badge key={r} tone="bad">{r}</Badge>)}
            </div>
          </Step>
        )}

        {run.review && (
          <Step title="Human review">
            <p className="text-sm text-muted">{run.review.reason}</p>
            <Badge tone="warn">{run.review.status}</Badge>
          </Step>
        )}

        {run.decision && (
          <Step title="Decision">
            <div className="flex items-center gap-2">
              <OutcomeBadge outcome={run.decision.outcome} />
              {run.decision.amount != null && (
                <span className="font-mono">{fmtMoney(run.decision.amount)}</span>
              )}
              <span className="text-xs text-muted">by {run.decision.decided_by}</span>
            </div>
            <p className="mt-1 text-sm text-muted">{run.decision.reason_summary}</p>
          </Step>
        )}
      </div>
    </div>
  );
}
