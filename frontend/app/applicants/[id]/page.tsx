"use client";

import { Pencil } from "lucide-react";
import Link from "next/link";
import { use } from "react";
import DecisionCard from "@/components/DecisionCard";
import WhyNote, { type Explain } from "@/components/WhyNote";
import { ButtonLink, QueryState } from "@/components/ui";
import { type Applicant, type ModelResult, type Why, useApplicant } from "@/lib/api";
import { COLLATERAL, INCOME_DOCS, maskPan } from "@/lib/application";
import { date, money } from "@/lib/format";

export default function ApplicantPage({ params }: { params: Promise<{ id: string }> }) {
  const id = Number(use(params).id);
  const q = useApplicant(id);
  const a = q.data;
  const ex = a?.explain as { traditional: Explain; creditsaathi: Explain } | undefined;

  return (
    <QueryState q={q}>
      {a && (
        <>
          <Link href="/applicants" className="text-[15px] text-secondary hover:underline">
            Saved applicants
          </Link>
          <header className="mb-8 mt-2 flex flex-wrap items-end justify-between gap-4">
            <div>
              <h1 className="text-[28px] font-semibold leading-tight">{a.name_tag}</h1>
              <p className="mt-1 text-muted">
                {a.age} years, {String(a.inputs.employment_type).toLowerCase()}.{" "}
                <span className="tabular">
                  {String(a.inputs.loan_type)} of {money(a.inputs.loan_amount as number)} for{" "}
                  {a.inputs.tenure_months as number} months.
                </span>
              </p>
            </div>
            <ButtonLink href={`/applicants/${a.id}/edit`} variant="secondary">
              <Pencil size={16} aria-hidden /> Edit applicant
            </ButtonLink>
          </header>

          <div className="grid gap-6 md:grid-cols-2">
            <DecisionCard title="Traditional" approved={a.traditional.approved} bureauScore={a.inputs.bureau_score as number | null}>
              <WhyNote system="Traditional" approved={a.traditional.approved} why={a.traditional.why} explain={ex?.traditional} />
            </DecisionCard>
            <DecisionCard title="CreditSaathi" approved={a.creditsaathi.approved} score={a.creditsaathi.score} highlight>
              <WhyNote system="CreditSaathi" approved={a.creditsaathi.approved} why={a.creditsaathi.why as Why} explain={ex?.creditsaathi} />
            </DecisionCard>
          </div>

          <Details a={a} />

          {a.transfer && <TransferDetail transfer={a.transfer as { se_only: ModelResult; with_transfer: ModelResult }} />}

          <p className="mt-8 text-[14px] text-muted">
            Scored by {a.model_name} on {date(a.updated_at)}.
          </p>
        </>
      )}
    </QueryState>
  );
}

function TransferDetail({ transfer }: { transfer: { se_only: ModelResult; with_transfer: ModelResult } }) {
  return (
    <section className="mt-10">
      <h2 className="text-[20px] font-semibold">Transfer learning</h2>
      <p className="mt-1 max-w-[70ch] text-muted">
        Two more models for self-employed applicants: one learned from 500 self-employed borrowers only, the other also
        learned from salaried borrowers.
      </p>
      <div className="mt-4 grid gap-6 md:grid-cols-2">
        <DecisionCard title="500 self-employed records only" approved={transfer.se_only.approved} score={transfer.se_only.score}>
          <WhyNote system="this model" approved={transfer.se_only.approved} why={transfer.se_only.why} />
        </DecisionCard>
        <DecisionCard title="With transfer" approved={transfer.with_transfer.approved} score={transfer.with_transfer.score}>
          <WhyNote system="this model" approved={transfer.with_transfer.approved} why={transfer.with_transfer.why} />
        </DecisionCard>
      </div>
    </section>
  );
}

function Details({ a }: { a: Applicant }) {
  const i = a.inputs as Record<string, unknown>;
  const loan = a.loan as {
    emi: number; total_emi: number; foir: number; ltv: number | null; secured: boolean;
    moratorium_months: number; repay_amount: number; co_foir: number | null; g_foir?: number | null;
  };
  const ids = [
    i.pan && `PAN ${maskPan(String(i.pan_number))}`,
    i.aadhaar && `Aadhaar ending ${i.aadhaar_last4}`,
    i.voter_id && "Voter ID",
    i.driving_licence && "Driving licence",
    i.passport && "Passport",
  ].filter(Boolean);
  const income = INCOME_DOCS.filter((d) => i[d.name]).map((d) => d.label);
  const rows: [string, React.ReactNode][] = [
    ["Loan", `${i.loan_type}${i.loan_purpose ? `: ${i.loan_purpose}` : ""}`],
    ["Amount and terms", `${money(i.loan_amount as number)} for ${i.tenure_months} months at ${i.interest_rate}% a year`],
    ...(i.loan_type === "Education loan"
      ? [["Course", `${i.edu_course} at ${i.edu_institute} (${i.edu_location === "Abroad" ? "abroad" : "in India"}), ${i.edu_course_months} months; total cost ${money(i.edu_total_cost as number)}${Number(i.edu_scholarship) ? `, scholarship ${money(i.edu_scholarship as number)}` : ""}; admission letter ${i.edu_admission_letter ? "received" : "not received"}`],
         ["Repayment starts", `After ${loan.moratorium_months} months (course plus one year); ${money(loan.repay_amount)} to repay with interest up to then`]] as [string, string][]
      : []),
    ["Monthly EMI", `${money(loan.emi)} (all EMIs ${money(loan.total_emi)}, ${loan.foir.toFixed(0)}% of ${i.has_co_applicant ? "combined " : ""}income)`],
    ["Security", loan.secured
      ? `${COLLATERAL[String(i.collateral_type)]?.label ?? "Collateral"}, worth ${money(i.asset_value as number)} (${loan.ltv?.toFixed(1)}% loan-to-value)`
      : "No collateral"],
    ["Household", `${a.audit.marital_status}, ${a.audit.dependents} dependent${a.audit.dependents === 1 ? "" : "s"}; ${a.audit.state} (${a.audit.city_tier})`],
    ["Work", `${i.employment_type}${i.employer_or_business ? `, ${i.employer_or_business}` : ""}, ${i.years_in_work} years`],
    ["Monthly take-home income", `${money(i.monthly_income as number)}${i.home_income_source ? ` from ${String(i.home_income_source).toLowerCase()}, received by ${String(i.income_received_via).toLowerCase()}` : ""}`],
    ...(i.has_co_applicant
      ? [["Co-applicant", `${i.co_name} (${String(i.co_relation).toLowerCase()}), ${String(i.co_occupation).toLowerCase()}, ${money(i.co_monthly_income as number)} a month, EMIs ${money(i.co_existing_emi as number)}, CIBIL ${i.co_no_credit_history ? "no credit history" : i.co_bureau_score ?? "none"}${loan.co_foir != null ? `; this EMI plus theirs is ${loan.co_foir.toFixed(0)}% of their income` : ""}`] as [string, string]]
      : []),
    ...(i.has_guarantor
      ? [["Guarantor", `${i.g_name} (${String(i.g_relation).toLowerCase()}), ${String(i.g_occupation).toLowerCase()}, ${money(i.g_monthly_income as number)} a month, EMIs ${money(i.g_existing_emi as number)}, CIBIL ${i.g_no_credit_history ? "no credit history" : i.g_bureau_score ?? "none"}${loan.g_foir != null ? `; this EMI plus theirs would be ${loan.g_foir.toFixed(0)}% of their income` : ""}`] as [string, string]]
      : []),
    ...(i.biz_turnover != null
      ? [["Business (bank statement and GST)", `Turnover ${money(i.biz_turnover as number)} a year; average balance ${money(i.biz_avg_balance as number)}; ${i.biz_bounces_6m} bounced payment(s) in 6 months; ${i.biz_gst_registered ? `GST returns filed ${i.biz_gst_months_filed} of 12 months` : "not GST-registered"}`] as [string, string]]
      : []),
    ["Identity and address proof", ids.join(", ") || "None"],
    ["Income proof", income.join(", ") || "None"],
    ["Credit report", i.no_credit_history ? "No credit history" :
      `CIBIL score ${i.bureau_score ?? "not available"}${i.card_utilisation != null ? `, credit card use ${i.card_utilisation}%` : ""}`],
  ];
  return (
    <section className="mt-10">
      <h2 className="text-[20px] font-semibold">Application</h2>
      <dl className="mt-4 divide-y divide-border rounded-lg border border-border">
        {rows.map(([k, v]) => (
          <div key={k} className="grid gap-1 px-5 py-3 sm:grid-cols-[220px_1fr]">
            <dt className="text-[15px] text-muted">{k}</dt>
            <dd className="tabular text-[15px]">{v}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
