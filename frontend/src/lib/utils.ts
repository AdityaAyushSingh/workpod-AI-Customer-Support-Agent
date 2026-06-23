export function cn(...parts: (string | false | null | undefined)[]): string {
  return parts.filter(Boolean).join(" ");
}

export function fmtMoney(amount: number | null | undefined, currency = "USD"): string {
  if (amount == null) return "—";
  return new Intl.NumberFormat("en-US", { style: "currency", currency }).format(amount);
}

export function fmtMs(ms: number | null | undefined): string {
  if (ms == null) return "—";
  return ms < 1000 ? `${ms} ms` : `${(ms / 1000).toFixed(2)} s`;
}

export function fmtTime(iso: string | undefined): string {
  if (!iso) return "";
  return new Date(iso).toLocaleString();
}

export function setAdminFlag(on: boolean) {
  if (typeof document === "undefined") return;
  document.cookie = on
    ? "rf_admin=1; path=/; samesite=lax; max-age=7200"
    : "rf_admin=; path=/; samesite=lax; max-age=0";
}
