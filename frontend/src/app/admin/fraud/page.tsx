"use client";

import { FraudPanel } from "@/components/admin/FraudPanel";

export default function FraudPage() {
  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-xl font-semibold">Fraud &amp; Trust</h1>
        <p className="text-sm text-muted">
          Deterministic karma, fraud-risk prediction, and pattern flags — computed in code, never by
          the model.
        </p>
      </div>
      <FraudPanel />
    </div>
  );
}
