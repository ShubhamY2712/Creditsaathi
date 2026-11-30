import ApplicantForm from "@/components/ApplicantForm";
import { PageHeader } from "@/components/ui";

export default function EnterApplicantPage() {
  return (
    <>
      <PageHeader
        title="Enter applicant"
        intro="Fill in the applicant, the loan, their documents and their credit report. Both decisions appear on the next screen."
      />
      <ApplicantForm />
    </>
  );
}
