"use client";

import { useSearchParams } from "next/navigation";
import { Suspense, useDeferredValue, useState } from "react";
import ApplicantTable from "@/components/ApplicantTable";
import { ButtonLink, Empty, PageHeader, QueryState } from "@/components/ui";
import { useApplicants } from "@/lib/api";
import { LOAN_TYPES } from "@/lib/application";

function SavedApplicants() {
  const onlyExtra = useSearchParams().get("filter") === "cs-approved-trad-declined";
  const [search, setSearch] = useState("");
  const [loanType, setLoanType] = useState("");
  const q = useApplicants(useDeferredValue(search));
  const all = (q.data ?? []).filter((a) => !onlyExtra || (a.creditsaathi.approved && !a.traditional.approved));
  const rows = all.filter((a) => !loanType || a.inputs.loan_type === loanType);
  const count = (t: string) => all.filter((a) => a.inputs.loan_type === t).length;

  return (
    <>
      <PageHeader
        title={onlyExtra ? "Approved by CreditSaathi, declined by Traditional" : "Saved applicants"}
        intro={onlyExtra ? undefined : "Everyone entered so far, newest first."}
        action={<ButtonLink href="/">Enter applicant</ButtonLink>}
      />
      <div className="mb-4 flex flex-wrap items-end gap-4">
        <label className="block w-full max-w-sm">
          <span className="mb-1 block text-[15px] font-medium">Search by name</span>
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full rounded-md border border-border px-3 py-2"
          />
        </label>
        <label className="block w-full max-w-xs">
          <span className="mb-1 block text-[15px] font-medium">Loan type</span>
          <select
            value={loanType}
            onChange={(e) => setLoanType(e.target.value)}
            className="w-full rounded-md border border-border bg-page px-3 py-2"
          >
            <option value="">All loan types ({all.length})</option>
            {Object.keys(LOAN_TYPES).map((t) => (
              <option key={t} value={t}>{t} ({count(t)})</option>
            ))}
          </select>
        </label>
        {q.data && (loanType || search) && (
          <p className="pb-2 text-[15px] text-muted tabular">
            Showing {rows.length} of {all.length}. Traditional approves {rows.filter((a) => a.traditional.approved).length}, CreditSaathi {rows.filter((a) => a.creditsaathi.approved).length}.
          </p>
        )}
      </div>
      <QueryState q={q}>
        {rows.length ? (
          <ApplicantTable rows={rows} />
        ) : (
          <Empty>
            {search || loanType
              ? `No applicant matches${search ? ` “${search}”` : ""}${loanType ? ` for ${loanType.toLowerCase()}s` : ""}.`
              : "No applicants yet. Enter the first applicant to see results here."}
          </Empty>
        )}
      </QueryState>
    </>
  );
}

export default function SavedApplicantsPage() {
  return (
    <Suspense>
      <SavedApplicants />
    </Suspense>
  );
}
