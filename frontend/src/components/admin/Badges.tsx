import { Badge } from "@/components/ui/Badge";

export function StatusBadge({ status }: { status?: string | null }) {
  const map: Record<string, "good" | "bad" | "warn" | "neutral" | "brand"> = {
    COMPLETED: "good",
    APPROVED: "good",
    DENIED: "bad",
    FAILED: "bad",
    ESCALATED: "warn",
    RUNNING: "brand",
    PENDING: "warn",
  };
  return <Badge tone={status ? map[status] || "neutral" : "neutral"}>{status || "—"}</Badge>;
}

export function OutcomeBadge({ outcome }: { outcome?: string | null }) {
  if (!outcome) return <Badge tone="neutral">none</Badge>;
  const tone = outcome === "APPROVED" ? "good" : outcome === "DENIED" ? "bad" : "warn";
  return <Badge tone={tone}>{outcome}</Badge>;
}

export function RiskBadge({ band }: { band?: string }) {
  const tone = band === "LOW" ? "good" : band === "HIGH" ? "bad" : "warn";
  return <Badge tone={band ? tone : "neutral"}>fraud: {band || "—"}</Badge>;
}

export function KarmaBadge({ band }: { band?: string }) {
  const tone =
    band === "TRUSTED" ? "good" : band === "BLOCKED" || band === "RISKY" ? "bad" : "neutral";
  return <Badge tone={band ? tone : "neutral"}>{band || "—"}</Badge>;
}
