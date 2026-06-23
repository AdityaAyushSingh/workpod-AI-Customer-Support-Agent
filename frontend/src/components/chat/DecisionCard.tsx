import { Badge } from "@/components/ui/Badge";
import { fmtMoney } from "@/lib/utils";
import type { Decision, RiskEvent } from "@/types";

const META: Record<string, { tone: "good" | "bad" | "warn"; title: string; icon: string; color: string }> = {
  APPROVED: { tone: "good", title: "Refund approved", icon: "✓", color: "#1a8a4f" },
  DENIED: { tone: "bad", title: "Refund denied", icon: "✕", color: "#e0322a" },
  ESCALATED: { tone: "warn", title: "Sent to a specialist", icon: "◷", color: "#b25c00" },
};

export function DecisionCard({ decision, risk }: { decision: Decision; risk: RiskEvent | null }) {
  const m = META[decision.outcome] || META.ESCALATED;

  return (
    <div className="animate-fade-up overflow-hidden rounded-3xl border border-border bg-panel shadow-card">
      <div className="flex items-center gap-3 px-5 pt-5">
        <span
          className="flex h-9 w-9 items-center justify-center rounded-full text-base font-semibold text-white"
          style={{ background: m.color }}
        >
          {m.icon}
        </span>
        <div className="flex-1">
          <div className="flex items-center gap-2">
            <span className="text-base font-semibold">{m.title}</span>
            <Badge tone={m.tone}>{decision.outcome}</Badge>
          </div>
        </div>
        {decision.amount != null && (
          <span className="text-2xl font-semibold tracking-tight">{fmtMoney(decision.amount)}</span>
        )}
      </div>

      <p className="px-5 pt-2 text-sm leading-relaxed text-muted">
        {decision.reason || decision.reason_summary}
      </p>

      {decision.failed_gates && decision.failed_gates.length > 0 && (
        <div className="flex flex-wrap gap-1.5 px-5 pt-3">
          {decision.failed_gates.map((g) => (
            <Badge key={g} tone="bad">{g}</Badge>
          ))}
        </div>
      )}

      {risk && (
        <div className="mt-4 flex flex-wrap items-center gap-1.5 border-t border-border bg-panel2/60 px-5 py-3 text-xs">
          <Badge tone={karmaTone(risk.karma_band)}>Trust · {risk.karma_band} {risk.karma_score}</Badge>
          <Badge tone={fraudTone(risk.fraud_band)}>Fraud · {risk.fraud_band}</Badge>
          {risk.patterns.map((p) => (
            <Badge key={p} tone="warn">{p}</Badge>
          ))}
        </div>
      )}

      <p className="px-5 py-3 text-[11px] text-muted">
        Computed by the policy &amp; fraud engines — not the language model.
      </p>
    </div>
  );
}

function karmaTone(b: string) {
  return b === "TRUSTED" ? "good" : b === "NEUTRAL" ? "neutral" : "bad";
}
function fraudTone(b: string) {
  return b === "LOW" ? "good" : b === "HIGH" ? "bad" : "warn";
}
