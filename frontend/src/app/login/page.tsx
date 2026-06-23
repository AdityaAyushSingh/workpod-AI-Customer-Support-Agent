"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { login } from "@/lib/api-client";
import { setAdminFlag } from "@/lib/utils";

export default function LoginPage() {
  const [email, setEmail] = useState("admin@refundagent.io");
  const [password, setPassword] = useState("admin12345");
  const [err, setErr] = useState("");
  const [loading, setLoading] = useState(false);
  const router = useRouter();

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setErr("");
    try {
      await login(email, password);
      setAdminFlag(true);
      router.push("/admin");
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Login failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="relative flex min-h-screen items-center justify-center overflow-hidden p-5">
      <div className="pointer-events-none absolute -top-24 left-1/2 h-72 w-72 -translate-x-1/2 rounded-full bg-brand/10 blur-3xl animate-blob" />
      <form onSubmit={submit} className="card w-full max-w-sm animate-fade-up p-7">
        <div className="text-center">
          <span className="mx-auto mb-3 flex h-11 w-11 items-center justify-center rounded-2xl bg-ink text-white">↩</span>
          <h1 className="text-xl font-semibold tracking-tight">Operations sign in</h1>
          <p className="mt-1 text-sm text-muted">Refund agent admin dashboard</p>
        </div>
        <div className="mt-6 space-y-3">
          <div>
            <label className="label">Email</label>
            <input className="input mt-1.5" value={email} onChange={(e) => setEmail(e.target.value)} />
          </div>
          <div>
            <label className="label">Password</label>
            <input className="input mt-1.5" type="password" value={password}
              onChange={(e) => setPassword(e.target.value)} />
          </div>
        </div>
        {err && <p className="mt-3 text-sm text-bad">{err}</p>}
        <button className="btn-primary mt-5 w-full" disabled={loading}>
          {loading ? "Signing in…" : "Sign in"}
        </button>
        <p className="mt-4 text-center text-[11px] leading-relaxed text-muted">
          Demo credentials are pre-filled. Authorization is enforced by the backend on every request.
        </p>
        <Link href="/" className="mt-3 block text-center text-xs text-muted transition-colors hover:text-ink">
          ← Back to customer chat
        </Link>
      </form>
    </div>
  );
}
