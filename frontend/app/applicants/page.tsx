"use client";

import { useSearchParams } from "next/navigation";
import { Suspense, useDeferredValue, useState } from "react";
import ApplicantTable from "@/components/ApplicantTable";
import { ButtonLink, Empty, PageHeader, QueryState } from "@/components/ui";
import { useApplicants } from "@/lib/api";

function SavedApplicants() {
  const onlyExtra = useSearchParams().get("filter") === "cs-approved-trad-declined";
  const [search, setSearch] = useState("");
  const q = useApplicants(useDeferredValue(search));
  const rows = (q.data ?? []).filter((a) => !onlyExtra || (a.creditsaathi.approved && !a.traditional.approved));

  return (
    <>
      <PageHeader
        title={onlyExtra ? "Approved by CreditSaathi, declined by Traditional" : "Saved applicants"}
        intro={onlyExtra ? undefined : "Everyone entered so far, newest first."}
        action={<ButtonLink href="/">Enter applicant</ButtonLink>}
      />
      <label className="mb-4 block max-w-sm">
        <span className="mb-1 block text-[15px] font-medium">Search by name</span>
        <input
          type="search"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="w-full rounded-md border border-border px-3 py-2"
        />
      </label>
      <QueryState q={q}>
        {rows.length ? (
          <ApplicantTable rows={rows} />
        ) : (
          <Empty>
            {search ? `No applicant matches “${search}”.` : "No applicants yet. Enter the first applicant to see results here."}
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
