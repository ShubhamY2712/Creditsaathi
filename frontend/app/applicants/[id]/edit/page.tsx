"use client";

import { use } from "react";
import ApplicantForm from "@/components/ApplicantForm";
import { PageHeader, QueryState } from "@/components/ui";
import { useApplicant, useMeta } from "@/lib/api";

export default function EditApplicantPage({ params }: { params: Promise<{ id: string }> }) {
  const id = Number(use(params).id);
  const meta = useMeta();
  const applicant = useApplicant(id);
  return (
    <>
      <PageHeader
        title={applicant.data ? `Edit ${applicant.data.name_tag}` : "Edit applicant"}
        intro="Saving scores the applicant again with the new details."
      />
      <QueryState q={{ isLoading: meta.isLoading || applicant.isLoading, error: meta.error ?? applicant.error }}>
        {meta.data && applicant.data && <ApplicantForm meta={meta.data} applicant={applicant.data} />}
      </QueryState>
    </>
  );
}
