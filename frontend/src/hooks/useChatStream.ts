"use client";

import { useCallback, useRef, useState } from "react";

import { streamChat } from "@/lib/api-client";
import type { ChatMessage, Decision, RiskEvent, SSEEvent, TraceItem } from "@/types";

const NODE_LABELS: Record<string, string> = {
  injection_guard: "Screening message for manipulation…",
  identify: "Identifying customer…",
  lookup: "Looking up profile & order…",
  verify_identity: "Verifying identity…",
  risk_assessment: "Assessing fraud & trust…",
  policy_tools: "Running refund policy…",
  reason: "Summarising reasoning…",
  decide: "Finalising decision…",
  human_review: "Routing to human review…",
  respond: "Writing reply…",
};

export interface ChatFields {
  email?: string | null;
  order_id?: string | null;
  zip?: string | null;
}

export function useChatStream() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [trace, setTrace] = useState<TraceItem[]>([]);
  const [status, setStatus] = useState("");
  const [decision, setDecision] = useState<Decision | null>(null);
  const [risk, setRisk] = useState<RiskEvent | null>(null);
  const [isStreaming, setStreaming] = useState(false);
  const convId = useRef<string | null>(null);

  const handle = useCallback((ev: SSEEvent) => {
    const push = (label: string) =>
      setTrace((t) => [...t, { kind: ev.type, label, data: ev.data, at: Date.now() }]);

    switch (ev.type) {
      case "status":
        if (ev.data.conversation_id) convId.current = ev.data.conversation_id as string;
        if (ev.data.node && ev.data.node !== "start") {
          setStatus(NODE_LABELS[ev.data.node as string] || (ev.data.node as string));
          push(`→ ${ev.data.node}`);
        }
        break;
      case "tool":
        push(`${ev.data.name} · ${ev.data.status} · ${ev.data.duration_ms}ms`);
        break;
      case "thought":
        push(`thought: ${ev.data.summary}`);
        break;
      case "risk":
        setRisk(ev.data as unknown as RiskEvent);
        push("risk assessment");
        break;
      case "policy":
        push(`policy ${ev.data.passed ? "passed" : "failed"}`);
        break;
      case "decision":
        setDecision(ev.data as unknown as Decision);
        push("decision finalised");
        break;
      case "review":
        setDecision({ outcome: "ESCALATED", amount: null, reason: ev.data.reason as string });
        push("escalated to human review");
        break;
      case "message":
        setMessages((m) => [...m, { role: "assistant", content: ev.data.content as string }]);
        break;
      case "error":
        push(`error: ${ev.data.message}`);
        break;
      case "done":
        setStatus("");
        break;
    }
  }, []);

  const send = useCallback(
    async (text: string, fields: ChatFields = {}) => {
      setMessages((m) => [...m, { role: "user", content: text }]);
      setTrace([]);
      setDecision(null);
      setRisk(null);
      setStreaming(true);
      setStatus("Starting…");
      try {
        await streamChat(
          { message: text, conversation_id: convId.current, ...fields },
          handle,
        );
      } catch {
        setMessages((m) => [
          ...m,
          { role: "assistant", content: "Sorry — I couldn't reach the agent. Please try again." },
        ]);
      } finally {
        setStreaming(false);
        setStatus("");
      }
    },
    [handle],
  );

  return { messages, trace, status, decision, risk, isStreaming, send };
}
