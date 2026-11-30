"use client";

import { use } from "react";
import ApplicantForm from "@/components/ApplicantForm";
import { PageHeader, QueryState } from "@/components/ui";
import { useApplicant } from "@/lib/api";

export default function EditApplicantPage({ params }: { params: Promise<{ id: string }> }) {
  const id = Number(use(params).id);
  const applicant = useApplicant(id);
  return (
    <>
      <PageHeader
        title={applicant.data ? `Edit ${applicant.data.name_tag}` : "Edit applicant"}
        intro="Saving scores the applicant again with the new details."
      />
      <QueryState q={applicant}>
        {applicant.data && <ApplicantForm applicant={applicant.data} />}
      </QueryState>
    </>
  );
}
