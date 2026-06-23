import type { SSEEvent } from "@/types";

export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export async function api<T = unknown>(
  path: string,
  opts: RequestInit = {},
): Promise<T> {
  // Spread opts FIRST, then set headers last so a caller's custom headers (e.g. the CSRF
  // token) merge with — rather than clobber — the default Content-Type.
  const { headers: callerHeaders, ...rest } = opts;
  const res = await fetch(`${API_BASE}${path}`, {
    credentials: "include",
    ...rest,
    headers: { "Content-Type": "application/json", ...(callerHeaders || {}) },
  });
  if (!res.ok) {
    throw new ApiError(res.status, await extractError(res));
  }
  return res.json() as Promise<T>;
}

/** Always return a readable string, even for FastAPI 422 list details. */
async function extractError(res: Response): Promise<string> {
  try {
    const body = await res.json();
    const d = body?.detail;
    if (typeof d === "string") return d;
    if (Array.isArray(d)) return d.map((e) => e?.msg || JSON.stringify(e)).join("; ");
    if (d) return JSON.stringify(d);
  } catch {
    /* not JSON */
  }
  return res.statusText || `Request failed (${res.status})`;
}

export async function login(email: string, password: string) {
  return api("/api/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
}

export async function logout() {
  try {
    await api("/api/auth/logout", { method: "POST" });
  } catch {
    /* ignore */
  }
}

export async function getCsrf(): Promise<string> {
  const r = await api<{ csrf_token: string }>("/api/auth/csrf");
  return r.csrf_token;
}

export interface ChatBody {
  message: string;
  conversation_id?: string | null;
  email?: string | null;
  order_id?: string | null;
  zip?: string | null;
}

/** Stream /api/chat as Server-Sent Events using fetch + a stream reader. */
export async function streamChat(
  body: ChatBody,
  onEvent: (ev: SSEEvent) => void,
  signal?: AbortSignal,
): Promise<void> {
  const res = await fetch(`${API_BASE}/api/chat`, {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  });
  if (!res.ok || !res.body) {
    throw new ApiError(res.status, `Chat failed (${res.status})`);
  }
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const frames = buffer.split("\n\n");
    buffer = frames.pop() || "";
    for (const frame of frames) {
      const line = frame.split("\n").find((l) => l.startsWith("data:"));
      if (!line) continue;
      try {
        onEvent(JSON.parse(line.slice(5).trim()) as SSEEvent);
      } catch {
        /* ignore malformed frame */
      }
    }
  }
}
