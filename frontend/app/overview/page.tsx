"use client";

import Link from "next/link";
import CountTable from "@/components/CountTable";
import { ButtonLink, Empty, PageHeader, QueryState } from "@/components/ui";
import { useOverview } from "@/lib/api";
import { xOfN } from "@/lib/format";

export default function OverviewPage() {
  const q = useOverview();
  const o = q.data;
  return (
    <>
      <PageHeader title="Overview" intro="Totals across every applicant entered in this app." />
      <QueryState q={q}>
        {o && o.total === 0 && (
          <Empty>
            No applicants yet. <Link href="/" className="text-secondary underline">Enter the first applicant</Link> to
            see results here.
          </Empty>
        )}
        {o && o.total > 0 && (
          <>
            <div className="mb-6 grid gap-4 sm:grid-cols-3">
              <Stat label="Applicants entered" value={String(o.total)} />
              <Stat label="Approved by Traditional" value={xOfN(o.approved.traditional, o.total)} />
              <Stat label="Approved by CreditSaathi" value={xOfN(o.approved.creditsaathi, o.total)} highlight />
            </div>
            <CountTable
              rows={[
                { key: "all", label: "All applicants", n: o.total, traditional: o.approved.traditional, creditsaathi: o.approved.creditsaathi },
                { key: "nch", label: "No credit history", n: o.no_credit_history.total, traditional: o.no_credit_history.traditional, creditsaathi: o.no_credit_history.creditsaathi },
              ]}
            />
            <div className="mt-6 flex flex-wrap items-center justify-between gap-4 rounded-lg border border-border px-6 py-5">
              <p className="text-[16px]">
                <span className="tabular text-[20px] font-semibold text-secondary">{o.cs_approved_trad_declined.count}</span>{" "}
                {o.cs_approved_trad_declined.count === 1 ? "applicant was" : "applicants were"} approved by CreditSaathi but
                declined by Traditional.
              </p>
              {o.cs_approved_trad_declined.count > 0 && (
                <ButtonLink href="/applicants?filter=cs-approved-trad-declined" variant="secondary">
                  See who
                </ButtonLink>
              )}
            </div>
          </>
        )}
      </QueryState>
    </>
  );
}

function Stat({ label, value, highlight = false }: { label: string; value: string; highlight?: boolean }) {
  return (
    <div className={`rounded-lg border border-border p-5 ${highlight ? "border-t-[3px] border-t-accent bg-card" : ""}`}>
      <p className="text-[14px] text-muted">{label}</p>
      <p className={`tabular mt-1 text-[28px] font-semibold ${highlight ? "text-secondary" : ""}`}>{value}</p>
    </div>
  );
}
