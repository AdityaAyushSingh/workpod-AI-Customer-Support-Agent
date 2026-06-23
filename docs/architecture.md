# Architecture

## System overview

```mermaid
flowchart LR
  subgraph Client["Browser"]
    Chat["Customer Chat UI<br/>(text + 🎤 voice)"]
    Admin["Admin Dashboard"]
  end

  subgraph FE["Next.js 16 (App Router)"]
    MW["middleware.ts (guards /admin)"]
    APIc["lib/api-client (fetch + SSE)"]
  end

  subgraph BE["FastAPI Backend"]
    Sec["Security Gate<br/>headers · CORS · rate-limit · authZ · CSRF · validation"]
    Auth["/api/auth/login → JWT (bcrypt, lockout)"]
    ChatAPI["/api/chat (SSE stream)"]
    AdminAPI["/api/admin/* (+ review queue)"]
    VoiceAPI["/api/voice/*"]
    Inj["Injection Guard"]
    Agent["LangGraph Agent (StateGraph)"]
    Fraud["Fraud & Trust Engine<br/>karma · risk · patterns"]
    Policy["Policy Engine (pure fns)"]
    Decide["finalize_decision()<br/>code-only · fail-closed · idempotent"]
    LLM["LLM Service (Groq abstraction)"]
    Audit["Audit Log (hash-chained)"]
  end

  subgraph Data["Persistent SQLite (seeded once) · in-memory for tests"]
    DB[("DataStore repository<br/>(swappable backend)")]
  end

  Chat --> APIc
  Admin --> APIc
  MW --> APIc
  APIc --> Sec
  Sec --> Auth
  Sec --> ChatAPI --> Inj --> Agent
  Sec --> AdminAPI --> DB
  Sec --> VoiceAPI
  Agent --> Fraud --> DB
  Agent --> Policy --> DB
  Agent --> LLM
  Agent --> Decide --> DB
  Decide --> Audit --> DB
```

## Agent workflow (LangGraph)

```mermaid
stateDiagram-v2
  [*] --> injection_guard
  injection_guard --> identify: sanitized (severe → human_review)
  identify --> lookup: identifiers extracted
  identify --> respond: need more info (clarify)
  lookup --> respond: not found / clarify
  lookup --> human_review: multiple matches
  lookup --> verify_identity: profile + order found
  verify_identity --> human_review: identity conflict
  verify_identity --> respond: missing factor (clarify)
  verify_identity --> decide: replay (already refunded/decided)
  verify_identity --> risk_assessment: identity verified
  risk_assessment --> decide: BLOCKED karma / HIGH fraud → auto-DENY
  risk_assessment --> human_review: MEDIUM / uncertain
  risk_assessment --> policy_tools: risk acceptable
  policy_tools --> reason
  policy_tools --> human_review: tool failure (fail closed)
  reason --> decide
  decide --> human_review: allowlist not fully satisfied
  decide --> respond: finalize_decision() (code-only, idempotent)
  human_review --> respond
  respond --> [*]
```

## Layering (clean architecture)

| Layer | Where | Responsibility |
|---|---|---|
| Presentation | `frontend/src/app`, `components` | Chat + admin UI (React, Tailwind, React Query) |
| Transport | `backend/app/api`, `schemas` | FastAPI routers, SSE, pydantic DTOs |
| Orchestration | `backend/app/agent` | LangGraph `StateGraph`, nodes, tools |
| Domain | `backend/app/policy`, `fraud`, `crm` | Pure executable policy + fraud functions |
| Infrastructure | `backend/app/llm`, `data`, `services`, `voice` | Groq provider, in-memory `DataStore`, trace, voice |
| Cross-cutting security | `backend/app/security` | Gate, injection guard, identity, idempotency, **decision gate**, hash-chained audit |

## Security invariant

The **decision path never flows through the LLM.** `security/decision_gate.finalize_decision()`
is the single authoritative writer of outcome + amount, recomputed from verified inputs. The
LLM only extracts identifiers, summarises, and phrases replies — it has no path to approve a
refund. Approval is an allowlist; anything missing/errored/ambiguous is denied with a concrete
reason or escalated to a human (fail closed).
