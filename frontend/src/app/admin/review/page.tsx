"use client";

import { ReviewQueue } from "@/components/admin/ReviewQueue";

export default function ReviewPage() {
  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-xl font-semibold">Human review queue</h1>
        <p className="text-sm text-muted">
          Uncertain cases land here — never auto-denied. Approving writes an immutable, replay-safe
          decision.
        </p>
      </div>
      <ReviewQueue />
    </div>
  );
}
