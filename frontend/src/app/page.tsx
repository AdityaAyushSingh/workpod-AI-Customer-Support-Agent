import Link from "next/link";

import { ChatWindow } from "@/components/chat/ChatWindow";
import { ScrollReveal } from "@/components/ScrollReveal";

const STEPS = [
  {
    n: "01", icon: "🪪", title: "Tell us what happened",
    body: "Describe your refund request in plain words. Add your order number, email, and shipping ZIP so we can verify it's you.",
  },
  {
    n: "02", icon: "🛡️", title: "We verify & assess",
    body: "Identity verification, the refund policy, and fraud & trust signals all run automatically — and you can watch each step live.",
  },
  {
    n: "03", icon: "✅", title: "Get a clear decision",
    body: "Approved, denied with the exact reason, or handed to a specialist when it's borderline. Every decision is computed by code, not guessed.",
  },
];

export default function Home() {
  return (
    <div className="min-h-screen">
      {/* Sticky frosted nav */}
      <header className="glass sticky top-0 z-30 border-b border-border">
        <div className="mx-auto flex max-w-5xl items-center justify-between px-5 py-3">
          <div className="flex items-center gap-2">
            <span className="flex h-6 w-6 items-center justify-center rounded-lg bg-ink text-xs text-white">↩</span>
            <span className="text-sm font-semibold tracking-tight">Refund Agent</span>
          </div>
          <Link href="/admin" className="text-sm text-muted transition-colors hover:text-ink">
            Admin&nbsp;→
          </Link>
        </div>
      </header>

      {/* Hero */}
      <section className="relative overflow-hidden">
        <div className="pointer-events-none absolute -top-24 left-1/2 h-72 w-72 -translate-x-1/2 rounded-full bg-brand/10 blur-3xl animate-blob" />
        <div className="mx-auto max-w-3xl px-5 pb-6 pt-16 text-center sm:pt-20">
          <div className="animate-fade-up">
            <span className="inline-flex items-center gap-2 rounded-full border border-border bg-panel px-3 py-1 text-xs text-muted">
              <span className="h-1.5 w-1.5 rounded-full bg-good" /> Identity-verified · policy-driven · fraud-aware
            </span>
          </div>
          <h1 className="mt-5 animate-fade-up text-4xl font-semibold leading-[1.05] tracking-tight sm:text-6xl [animation-delay:60ms]">
            Refunds, resolved
            <br />
            in seconds.
          </h1>
          <p className="mx-auto mt-5 max-w-xl animate-fade-up text-lg leading-relaxed text-muted [animation-delay:140ms]">
            An AI support agent that verifies your identity, checks the policy, weighs fraud
            signals, and decides — transparently, every step shown.
          </p>
        </div>
      </section>

      {/* Chat */}
      <section className="mx-auto max-w-5xl px-5 pb-20">
        <div className="animate-fade-up [animation-delay:220ms]">
          <ChatWindow />
        </div>
      </section>

      {/* How it works */}
      <section className="border-t border-border bg-panel/60">
        <div className="mx-auto max-w-5xl px-5 py-16 sm:py-20">
          <ScrollReveal className="text-center">
            <h2 className="text-3xl font-semibold tracking-tight sm:text-4xl">How it works</h2>
            <p className="mx-auto mt-3 max-w-lg text-muted">
              Three steps, fully automated — with a human in the loop whenever it matters.
            </p>
          </ScrollReveal>
          <div className="mt-12 grid gap-5 md:grid-cols-3">
            {STEPS.map((s, i) => (
              <ScrollReveal key={s.n} delay={i * 120}>
                <div className="card h-full transition-transform duration-300 hover:-translate-y-1">
                  <div className="flex items-center justify-between">
                    <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-panel2 text-xl">
                      {s.icon}
                    </span>
                    <span className="font-mono text-xs text-muted">{s.n}</span>
                  </div>
                  <h3 className="mt-4 text-lg font-semibold">{s.title}</h3>
                  <p className="mt-2 text-sm leading-relaxed text-muted">{s.body}</p>
                </div>
              </ScrollReveal>
            ))}
          </div>
        </div>
      </section>

      <footer className="border-t border-border">
        <div className="mx-auto flex max-w-5xl flex-col items-center justify-between gap-2 px-5 py-8 text-xs text-muted sm:flex-row">
          <span>AI Refund Support — a demonstration. No real payments are processed.</span>
          <Link href="/admin" className="transition-colors hover:text-ink">Operations dashboard →</Link>
        </div>
      </footer>
    </div>
  );
}
