"use client";

import { cn } from "@/lib/utils";

const base =
  "inline-flex items-center justify-center rounded-full border border-border bg-panel " +
  "text-sm transition-all duration-200 hover:bg-panel2 hover:-translate-y-0.5";

export function VoiceControls({
  supported,
  voiceMode,
  listening,
  onToggleMode,
  onMic,
}: {
  supported: boolean;
  voiceMode: boolean;
  listening: boolean;
  onToggleMode: () => void;
  onMic: () => void;
}) {
  if (!supported) return null;
  return (
    <div className="flex shrink-0 items-center gap-1.5">
      <button
        type="button"
        onClick={onToggleMode}
        title="Auto-speak replies"
        className={cn(base, "px-3 py-2.5 text-xs", voiceMode && "border-brand text-brand")}
      >
        {voiceMode ? "🔊" : "🔈"}
      </button>
      <button
        type="button"
        onClick={onMic}
        title="Click and speak"
        className={cn(base, "h-[42px] w-[42px]", listening && "border-brand text-brand animate-pulse")}
      >
        🎤
      </button>
    </div>
  );
}
