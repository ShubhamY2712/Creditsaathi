"use client";

import Link from "next/link";
import TransferRow from "@/components/TransferRow";
import { Empty, PageHeader, QueryState } from "@/components/ui";
import { useTransfer } from "@/lib/api";
import { xOfN } from "@/lib/format";

export default function TransferPage() {
  const q = useTransfer();
  const t = q.data;
  return (
    <>
      <PageHeader
        title="Transfer learning"
        intro="Lenders have few repayment records for self-employed borrowers. Here each self-employed applicant is scored by a model trained on just 500 self-employed records, and by the same model after it also learned from salaried borrowers."
      />
      <QueryState q={q}>
        {t && t.totals.n === 0 && (
          <Empty>
            No self-employed applicants yet. <Link href="/" className="text-secondary underline">Enter one</Link> to compare
            the three decisions.
          </Empty>
        )}
        {t && t.totals.n > 0 && (
          <>
            <dl className="mb-6 grid gap-4 sm:grid-cols-3">
              <Total label="Traditional" value={xOfN(t.totals.traditional, t.totals.n)} />
              <Total label="500 self-employed only" value={xOfN(t.totals.se_only, t.totals.n)}
                note={`Score alone: ${t.totals.se_only_model}`} />
              <Total label="With transfer" value={xOfN(t.totals.with_transfer, t.totals.n)} highlight
                note={`Score alone: ${t.totals.with_transfer_model}`} />
            </dl>
            <p className="-mt-2 mb-6 max-w-[70ch] text-[14px] text-muted">
              Approvals include the same lending routes as the main model (co-applicant, guarantor, cash flow) and the
              same bank checks. &ldquo;Score alone&rdquo; counts applicants whose model score clears that model&apos;s
              own line (771 and 784); this is the comparison reported in the paper.
            </p>
            <ul className="space-y-3">
              {t.rows.map((r) => (
                <TransferRow key={r.id} row={r} />
              ))}
            </ul>
          </>
        )}
      </QueryState>
    </>
  );
}

function Total({ label, value, highlight = false, note }: { label: string; value: string; highlight?: boolean; note?: string }) {
  return (
    <div className={`rounded-lg border border-border p-5 ${highlight ? "border-t-[3px] border-t-accent bg-card" : ""}`}>
      <dt className="text-[14px] text-muted">{label} approved</dt>
      <dd className={`tabular mt-1 text-[28px] font-semibold ${highlight ? "text-secondary" : ""}`}>{value}</dd>
      {note && <dd className="tabular mt-1 text-[14px] text-muted">{note}</dd>}
    </div>
  );
}
