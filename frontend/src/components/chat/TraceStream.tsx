import type { TraceItem } from "@/types";

const KIND_DOT: Record<string, string> = {
  tool: "bg-brand",
  risk: "bg-warn",
  policy: "bg-ink/50",
  decision: "bg-good",
  review: "bg-warn",
  error: "bg-bad",
  status: "bg-ink/30",
  thought: "bg-ink/30",
};

export function TraceStream({
  trace,
  status,
  streaming,
}: {
  trace: TraceItem[];
  status: string;
  streaming: boolean;
}) {
  return (
    <div className="card flex h-[58vh] min-h-[440px] flex-col overflow-hidden p-5">
      <div className="flex items-center justify-between">
        <div className="label">Live activity</div>
        {streaming && (
          <span className="flex items-center gap-1.5 text-xs text-brand">
            <span className="h-1.5 w-1.5 rounded-full bg-brand animate-pulse" /> running
          </span>
        )}
      </div>

      {trace.length === 0 ? (
        <p className="mt-3 text-sm leading-relaxed text-muted">
          As the agent works, each step — identity check, fraud &amp; trust scoring, refund
          policy, and the final decision — streams here in real time.
        </p>
      ) : (
        <ol className="mt-3 flex-1 space-y-2.5 overflow-y-auto pr-1">
          {trace.map((t, i) => (
            <li key={i} className="flex items-start gap-2.5 text-xs">
              <span className={`mt-1 h-1.5 w-1.5 shrink-0 rounded-full ${KIND_DOT[t.kind] || "bg-ink/30"}`} />
              <span className="leading-snug text-ink/90">{t.label}</span>
            </li>
          ))}
        </ol>
      )}

      {status && (
        <div className="mt-3 border-t border-border pt-3 text-xs text-muted">{status}</div>
      )}
      <p className="mt-3 border-t border-border pt-3 text-[11px] leading-relaxed text-muted">
        The decision is computed by code — the AI explains, it never decides.
      </p>
    </div>
  );
}
