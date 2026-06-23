"use client";

import { AuditTrail } from "@/components/admin/AuditTrail";
import { SecurityPanel } from "@/components/admin/SecurityPanel";

export default function SecurityPage() {
  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-xl font-semibold">Security &amp; Audit</h1>
        <p className="text-sm text-muted">
          Blocked bypass attempts and the hash-chained audit log — tamper any record and the
          integrity check reports where it broke.
        </p>
      </div>
      <SecurityPanel />
      <AuditTrail />
    </div>
  );
}
