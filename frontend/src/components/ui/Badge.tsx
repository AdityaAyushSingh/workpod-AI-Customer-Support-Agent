import { cn } from "@/lib/utils";

type Tone = "neutral" | "good" | "bad" | "warn" | "brand";

const TONES: Record<Tone, string> = {
  neutral: "bg-[#e5e5ea] text-ink",
  good: "bg-good/15 text-good",
  bad: "bg-bad/15 text-bad",
  warn: "bg-warn/15 text-warn",
  brand: "bg-brand/15 text-brand",
};

export function Badge({
  children,
  tone = "neutral",
  className,
}: {
  children: React.ReactNode;
  tone?: Tone;
  className?: string;
}) {
  return <span className={cn("badge", TONES[tone], className)}>{children}</span>;
}
