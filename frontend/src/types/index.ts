export type SSEEventType =
  | "status" | "thought" | "tool" | "risk" | "policy" | "decision"
  | "review" | "message" | "error" | "done";

export interface SSEEvent {
  type: SSEEventType;
  data: Record<string, unknown>;
}

export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
}

export interface Decision {
  outcome: "APPROVED" | "DENIED" | "ESCALATED";
  amount: number | null;
  reason?: string;
  reason_summary?: string;
  failed_gates?: string[];
  order_id?: string;
  decided_by?: string;
  processed?: boolean;
}

export interface RiskEvent {
  karma_score: number;
  karma_band: string;
  fraud_score: number;
  fraud_band: string;
  patterns: string[];
  rationale: string;
  routing?: string;
}

export interface TraceItem {
  kind: SSEEventType;
  label: string;
  data: Record<string, unknown>;
  at: number;
}

export interface Overview {
  runs: number;
  approved: number;
  denied: number;
  escalated: number;
  errors: number;
  pending_reviews: number;
  avg_duration_ms: number;
  recent_runs: RunSummary[];
}

export interface RunSummary {
  id: string;
  conversation_id: string;
  user_message: string;
  status: string;
  outcome: string | null;
  identity_verified: boolean;
  injection_flags: string[];
  duration_ms: number | null;
  started_at: string;
}
