"use client";

import ApplicantForm from "@/components/ApplicantForm";
import { PageHeader, QueryState } from "@/components/ui";
import { useMeta } from "@/lib/api";

export default function EnterApplicantPage() {
  const meta = useMeta();
  return (
    <>
      <PageHeader
        title="Enter applicant"
        intro="Fill in the applicant, the loan, their KYC documents and their credit report. Both decisions appear on the next screen."
      />
      <QueryState q={meta}>{meta.data && <ApplicantForm meta={meta.data} />}</QueryState>
    </>
  );
}
