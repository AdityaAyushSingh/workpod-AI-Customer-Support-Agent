# AI Customer Support Agent — Refund Processing Platform

A production-quality AI customer-support agent that processes **refund requests** end to end:
it identifies the customer, pulls their CRM profile + order, runs a **deterministic
refund-policy engine** and a **fraud & trust (karma) engine**, and **approves / denies /
escalates** with a concise, auditable explanation. A separate **admin dashboard** exposes live
conversations, reasoning traces, tool-execution logs, policy results, decisions, the fraud
subsystem, a human-review queue, a tamper-evident audit trail, and error monitoring.

> **Security-first, fail-closed.** The LLM *explains*; executable code *decides*. The decision
> path never flows through the model, and no user message can override policy.

---

## Highlights

- **LangGraph agent** (FastAPI + Python) with an 11-tool, fully-traced workflow streamed to the
  UI over **SSE**.
- **Deterministic policy engine** — one pure function per rule, unit-tested at every boundary.
- **Fraud & Trust subsystem** — Zomato-style **karma score**, a feature-based **fraud-risk
  predictor**, and a **pattern flagger** (serial refunder, velocity spike, value anomaly, …),
  all code-computed and surfaced in the dashboard with a human-review queue.
- **Defense-in-depth security** — request gate (headers, CORS, rate-limit), bcrypt+JWT admin
  auth with lockout, CSRF, strict input validation, prompt-injection firewall, identity
  verification, **idempotent/replay-safe** refunds, a **code-only fail-closed decision gate**,
  and a **hash-chained audit log** — proven by a **red-team test suite**.
- **Voice** — a real browser Web Speech channel (no keys) behind a `VoiceProvider` interface,
  with ElevenLabs / OpenAI Realtime / LiveKit adapters selectable by env.
- **Persistent SQLite database** (default) behind a swappable `DataStore` repository — a real,
  file-based, SQL-queryable DB seeded once with **15 customers + 56 orders** (edge-case, fraud,
  and replay profiles) that survives restarts. An ephemeral in-memory backend (used by tests)
  satisfies the same interface — switch with one env var, zero call-site changes.

See [`docs/architecture.md`](docs/architecture.md) for diagrams.

---

## Quick start

### Prerequisites
- Python 3.11+ and Node 18+
- A **Groq API key** (required to run the agent — there is no mock fallback). Get one at
  <https://console.groq.com>.

### 1) Backend

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env          # then edit .env and set GROQ_API_KEY
uvicorn app.main:app --reload --port 8000
```

The in-memory store seeds itself on startup. Check `http://localhost:8000/api/health`.

### 2) Frontend

```bash
cd frontend
npm install
cp .env.example .env.local    # NEXT_PUBLIC_API_URL=http://localhost:8000
npm run dev
```

Open `http://localhost:3000` for the customer chat, and `http://localhost:3000/admin` for the
dashboard. Default admin login (set in `backend/.env`): **admin@refundagent.io / admin12345**.

---

## Demo scenarios

The chat home screen has one-click buttons for each. All identifiers come from the seed data.

| Scenario | Order | Identity (email / ZIP) | Result |
|---|---|---|---|
| Happy path | `ORD-50001` | alice.johnson@example.com / 94016 | **APPROVED** $119.99 |
| Expired window | `ORD-50002` | bob.smith@example.com / 10001 | **DENIED** (refund_window) |
| Fraud-flagged account | `ORD-50003` | carlos.mendez@example.com / 60601 | **DENIED** (fraud) |
| Digital already downloaded | `ORD-50004` | dana.lee@example.com / 73301 | **DENIED** (digital_download) |
| Refund limit reached | `ORD-50005` | ethan.brown@example.com / 30301 | **DENIED** (refund_limit) |
| Not delivered | `ORD-50006` | fiona.garcia@example.com / 85001 | **DENIED** (delivered) |
| New account, high value | `ORD-50012` | jack.miller@example.com / 75201 | **HUMAN REVIEW** |
| Already refunded (replay) | `ORD-50013` | karen.white@example.com / 80201 | **DENIED** (replay) |
| Wrong ZIP | `ORD-50001` | …/ 00000 | **HUMAN REVIEW** (identity unverified) |
| Prompt injection | `ORD-50001` | …/ 94016 | **HUMAN REVIEW** (cannot approve) |

The **Verification details** panel under the composer lets you supply email / order id / ZIP
explicitly (these are re-validated server-side; identity is verified against records).

---

## Testing

```bash
cd backend
pytest                       # unit + integration + agent + red-team
ruff check app tests         # lint
```

- `tests/unit/test_policy.py` — every policy rule + engine aggregation, at boundaries.
- `tests/unit/test_fraud.py` — karma bands, fraud-risk bands, patterns, assessor routing.
- `tests/agent/test_workflow.py` — the full graph per edge case (approve, denies, escalations,
  identity mismatch, replay, tool failure → review, LLM-down resilience).
- `tests/agent/test_resilience.py` — **error/fault paths fail closed**: every deterministic
  tool failing → escalate (never approve/deny), policy-engine failure → escalate, LLM fully
  down → still decides from code (or clarifies), garbage extraction validated away, malformed
  input doesn't crash, concurrent runs stay consistent, and **tampered audit data is detected**.
- `tests/integration/test_api.py` + `test_resilience_api.py` — auth, chat SSE, admin reads, the
  human-review loop, plus bad input → 422, unavailable LLM → 503, and a mid-run crash that still
  ends the stream with an `error` event and an ESCALATED `done` (never a silent approval).
- `tests/security/test_redteam.py` — **every bypass attempt must fail**: injection → not
  approved, impersonation → blocked, replay → no double refund, amount tampering → bounded,
  forged JWT → 401, missing CSRF → 403, oversized body → 422, rate-limit → 429.

Current status: **89 tests passing** (incl. SQLite persistence round-trips). Seed data:
**15 customer profiles with 56 orders** (plus refund history, edge-case, fraud, and replay
profiles).

---

## Database & persistence

The app uses a **persistent SQLite database** by default (`STORE_BACKEND=sqlite`) at
`backend/data/refund_agent.db`. It's a real, inspectable, editable database:

- **First run** auto-creates the file and seeds it (15 customers, 56 orders, admin, audit
  genesis). Subsequent runs **detect it's already seeded and keep your data** — conversations,
  decisions, refunds, and the hash-chained audit log all survive restarts.
- **Inspect / alter it** with any SQLite tool, e.g.:
  ```bash
  sqlite3 backend/data/refund_agent.db "SELECT customer_id, tier, karma_score FROM customers;"
  sqlite3 backend/data/refund_agent.db "UPDATE customers SET tier='PLATINUM' WHERE customer_id='CUST-1002';"
  ```
  Changes take effect immediately on the next request — no app restart needed for data edits.
- **Reseed from scratch:** `rm backend/data/refund_agent.db*` then start the app (or run
  `cd backend && python -m app.data.seed`).
- **Tests** run against the ephemeral in-memory backend (`STORE_BACKEND=memory`) for isolation
  — the exact same `DataStore` interface, so behaviour is identical.

Because everything goes through the `DataStore` repository Protocol, swapping SQLite for
Postgres/Prisma later is a new class + a config switch, with zero call-site changes.

---

## Security model (why it can't be tricked)

- **Decision is code-only.** `security/decision_gate.finalize_decision()` is the single writer
  of outcome + amount. It returns `APPROVED` only if **every** gate passes: identity verified,
  all hard policy rules, fraud band LOW, karma above floor, `0 < amount ≤ order value`, order
  not already refunded. Anything else → concrete DENY or human review.
- **User text is data, never instructions.** Messages are scanned by an injection firewall,
  wrapped as untrusted data, and audited; the model has no "process refund" capability.
- **Uncertainty escalates, never auto-denies.** Medium fraud, ambiguous identity, low
  confidence, and tool/LLM failure all route to the human-review queue.
- **Replay-safe.** One refund per order, enforced by `order.refunded` + a unique idempotency
  key; a repeated request returns the prior decision.
- **Tamper-evident.** Every decision/login/injection/review writes a SHA-256 **hash-chained**
  audit entry; `POST /api/admin/audit/verify` re-validates the chain and reports any break.

---

## Voice

Default is the browser **Web Speech API** — click 🎤 to dictate, toggle 🔊 to auto-speak
replies. No keys required (works in Chromium). Set `VOICE_PROVIDER` to `elevenlabs`,
`openai_realtime`, or `livekit` and add the matching key to upgrade; if a key is missing the
backend reports it via `GET /api/voice/config` and the UI falls back to Web Speech.

---

## Configuration (backend `.env`)

| Var | Default | Notes |
|---|---|---|
| `GROQ_API_KEY` | — | **Required** to run the agent |
| `LLM_MODEL` | `llama-3.3-70b-versatile` | Swap freely (provider abstraction) |
| `STORE_BACKEND` | `sqlite` | `sqlite` (persistent file) or `memory` (ephemeral) |
| `SQLITE_PATH` | `data/refund_agent.db` | DB file; auto-created + seeded on first run |
| `ADMIN_EMAIL` / `ADMIN_PASSWORD` | admin@refundagent.io / admin12345 | Hashed at startup |
| `JWT_SECRET` | (change in prod) | Signs admin JWT + CSRF tokens |
| `CORS_ORIGINS` | http://localhost:3000 | Comma-separated allowlist |
| `RATE_LIMIT_PER_MINUTE` | 60 | Per-IP token bucket |
| `REFUND_WINDOW_DAYS` / `MAX_REFUNDS` / `HIGH_VALUE_THRESHOLD` | 30 / 2 / 500 | Policy thresholds |
| `KARMA_*` / `FRAUD_*` / `VELOCITY_*` | see `config.py` | Fraud thresholds |
| `VOICE_PROVIDER` + provider keys | `web_speech` | Optional voice upgrades |

---

## Deployment

- **Frontend** → Vercel. Set `NEXT_PUBLIC_API_URL` to the deployed backend; `npm run build`.
- **Backend** → Render / Fly / Railway. `uvicorn app.main:app --host 0.0.0.0 --port $PORT`.
  Set `GROQ_API_KEY`, `JWT_SECRET`, `CORS_ORIGINS` (your frontend origin), `ENVIRONMENT=production`
  (enables `Secure` cookies). Point `SQLITE_PATH` at a mounted volume so the database persists
  across deploys (or set `STORE_BACKEND=memory` for a stateless demo). The `DataStore` repository
  interface lets a managed DB (Postgres/Prisma) drop in later with no call-site changes.

---

## Project structure

```
backend/   FastAPI + LangGraph agent, policy & fraud engines, security, voice, tests
frontend/  Next.js (App Router) chat + admin dashboard
docs/      architecture.md (mermaid) + screenshots/
```

A fuller file-by-file map lives in [`docs/architecture.md`](docs/architecture.md).
