import { fmtMs } from "@/lib/utils";
import type { Overview } from "@/types";

export function KpiCards({ o }: { o: Overview }) {
  const items = [
    { label: "Runs", value: o.runs, tone: "text-ink" },
    { label: "Approved", value: o.approved, tone: "text-good" },
    { label: "Denied", value: o.denied, tone: "text-bad" },
    { label: "Escalated", value: o.escalated, tone: "text-warn" },
    { label: "Pending review", value: o.pending_reviews, tone: "text-warn" },
    { label: "Errors", value: o.errors, tone: "text-bad" },
    { label: "Avg duration", value: fmtMs(o.avg_duration_ms), tone: "text-ink" },
  ];
  return (
    <div className="grid grid-cols-2 gap-3 md:grid-cols-4 xl:grid-cols-7">
      {items.map((it) => (
        <div key={it.label} className="card">
          <div className="label">{it.label}</div>
          <div className={`mt-1 text-2xl font-semibold ${it.tone}`}>{it.value}</div>
        </div>
      ))}
    </div>
  );
}
