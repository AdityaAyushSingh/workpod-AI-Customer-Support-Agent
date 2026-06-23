export function KarmaGauge({ score }: { score: number }) {
  const pct = Math.max(0, Math.min(100, score));
  const color = pct >= 75 ? "#22c55e" : pct >= 40 ? "#5b8cff" : pct >= 15 ? "#f59e0b" : "#ef4444";
  return (
    <div className="space-y-1">
      <div className="flex items-center justify-between text-xs">
        <span className="text-muted">Karma</span>
        <span className="font-mono font-semibold">{pct.toFixed(0)}</span>
      </div>
      <div className="h-2 w-full rounded-full bg-[#e5e5ea]">
        <div
          className="h-2 rounded-full transition-all"
          style={{ width: `${pct}%`, background: color }}
        />
      </div>
    </div>
  );
}
