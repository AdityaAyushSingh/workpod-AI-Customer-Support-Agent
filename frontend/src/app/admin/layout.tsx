"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect } from "react";

import { api, ApiError, logout } from "@/lib/api-client";
import { cn, setAdminFlag } from "@/lib/utils";

const NAV = [
  { href: "/admin", label: "Overview" },
  { href: "/admin/conversations", label: "Conversations" },
  { href: "/admin/review", label: "Review queue" },
  { href: "/admin/fraud", label: "Fraud & trust" },
  { href: "/admin/decisions", label: "Decisions" },
  { href: "/admin/escalations", label: "Escalations" },
  { href: "/admin/security", label: "Security & audit" },
  { href: "/admin/errors", label: "Errors" },
];

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();

  useEffect(() => {
    // Defense in depth: confirm the backend still accepts us.
    api("/api/admin/overview").catch((e) => {
      if (e instanceof ApiError && e.status === 401) {
        setAdminFlag(false);
        router.push("/login");
      }
    });
  }, [router]);

  async function signOut() {
    await logout();
    setAdminFlag(false);
    router.push("/login");
  }

  return (
    <div className="flex min-h-screen">
      <aside className="sticky top-0 hidden h-screen w-60 shrink-0 flex-col border-r border-border bg-panel/70 p-4 backdrop-blur md:flex">
        <div className="mb-5 flex items-center gap-2 px-1">
          <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-ink text-xs text-white">↩</span>
          <div>
            <div className="text-sm font-semibold leading-tight">Refund Agent</div>
            <div className="text-[11px] text-muted">Operations</div>
          </div>
        </div>
        <nav className="space-y-0.5">
          {NAV.map((n) => {
            const active = pathname === n.href;
            return (
              <Link
                key={n.href}
                href={n.href}
                className={cn(
                  "block rounded-xl px-3 py-2 text-sm transition-colors",
                  active ? "bg-ink text-white" : "text-ink/70 hover:bg-panel2 hover:text-ink",
                )}
              >
                {n.label}
              </Link>
            );
          })}
        </nav>
        <div className="mt-auto space-y-0.5 border-t border-border pt-4">
          <Link href="/" className="block rounded-xl px-3 py-2 text-sm text-ink/70 transition-colors hover:bg-panel2 hover:text-ink">
            ← Customer chat
          </Link>
          <button
            onClick={signOut}
            className="block w-full rounded-xl px-3 py-2 text-left text-sm text-ink/70 transition-colors hover:bg-panel2 hover:text-ink"
          >
            Sign out
          </button>
        </div>
      </aside>
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Compact top nav for screens without the sidebar */}
        <div className="glass sticky top-0 z-20 border-b border-border md:hidden">
          <div className="flex items-center justify-between px-4 py-3">
            <div className="flex items-center gap-2">
              <span className="flex h-6 w-6 items-center justify-center rounded-lg bg-ink text-xs text-white">↩</span>
              <span className="text-sm font-semibold">Refund Agent</span>
            </div>
            <button onClick={signOut} className="text-sm text-muted hover:text-ink">Sign out</button>
          </div>
          <nav className="flex gap-1.5 overflow-x-auto px-4 pb-3">
            {NAV.map((n) => {
              const active = pathname === n.href;
              return (
                <Link
                  key={n.href}
                  href={n.href}
                  className={cn(
                    "whitespace-nowrap rounded-full border px-3 py-1.5 text-xs transition-colors",
                    active
                      ? "border-ink bg-ink text-white"
                      : "border-border bg-panel text-ink/70 hover:text-ink",
                  )}
                >
                  {n.label}
                </Link>
              );
            })}
          </nav>
        </div>

        <main className="min-w-0 flex-1 overflow-auto px-5 py-8 sm:px-8">
          <div className="mx-auto max-w-6xl">{children}</div>
        </main>
      </div>
    </div>
  );
}
