"use client";

import { useState } from "react";

import { VoiceControls } from "@/components/chat/VoiceControls";
import type { ChatFields } from "@/hooks/useChatStream";

export function Composer({
  onSend,
  disabled,
  voice,
}: {
  onSend: (text: string, fields: ChatFields) => void;
  disabled: boolean;
  voice: {
    supported: boolean;
    voiceMode: boolean;
    listening: boolean;
    setVoiceMode: (v: boolean) => void;
    listen: (cb: (t: string) => void) => void;
  };
}) {
  const [text, setText] = useState("");
  const [email, setEmail] = useState("");
  const [orderId, setOrderId] = useState("");
  const [zip, setZip] = useState("");
  const [showDetails, setShowDetails] = useState(true);

  const submit = () => {
    const t = text.trim();
    if (!t || disabled) return;
    onSend(t, {
      email: email.trim() || null,
      order_id: orderId.trim() || null,
      zip: zip.trim() || null,
    });
    setText("");
  };

  return (
    <div className="card p-4">
      {/* Verification details */}
      <button
        type="button"
        onClick={() => setShowDetails((s) => !s)}
        className="flex items-center gap-1.5 text-xs font-medium text-muted transition-colors hover:text-ink"
      >
        <span className="transition-transform" style={{ transform: showDetails ? "rotate(90deg)" : "" }}>›</span>
        Verification details
        <span className="font-normal text-muted/80">— for your identity check</span>
      </button>
      {showDetails && (
        <div className="mt-2.5 grid grid-cols-1 gap-2 sm:grid-cols-3">
          <input className="input" placeholder="Email" value={email}
            onChange={(e) => setEmail(e.target.value)} />
          <input className="input" placeholder="Order ID (ORD-…)" value={orderId}
            onChange={(e) => setOrderId(e.target.value)} />
          <input className="input" placeholder="Shipping ZIP" value={zip}
            onChange={(e) => setZip(e.target.value)} />
        </div>
      )}

      {/* Message row */}
      <div className="mt-3 flex items-end gap-2">
        <textarea
          className="input min-h-[46px] resize-none py-3"
          rows={1}
          placeholder="Describe your refund request…"
          value={text}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              submit();
            }
          }}
        />
        <VoiceControls
          supported={voice.supported}
          voiceMode={voice.voiceMode}
          listening={voice.listening}
          onToggleMode={() => voice.setVoiceMode(!voice.voiceMode)}
          onMic={() => voice.listen((t) => setText((prev) => (prev ? prev + " " : "") + t))}
        />
        <button className="btn-primary shrink-0" onClick={submit} disabled={disabled}>
          {disabled ? "Sending…" : "Send"}
        </button>
      </div>
    </div>
  );
}
