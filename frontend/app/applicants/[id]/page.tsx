"use client";

import { Pencil } from "lucide-react";
import Link from "next/link";
import { use } from "react";
import DecisionCard from "@/components/DecisionCard";
import WhyNote from "@/components/WhyNote";
import { ButtonLink, QueryState } from "@/components/ui";
import { type ModelResult, type Why, useApplicant } from "@/lib/api";
import { date, ltv, money } from "@/lib/format";

export default function ApplicantPage({ params }: { params: Promise<{ id: string }> }) {
  const id = Number(use(params).id);
  const q = useApplicant(id);
  const a = q.data;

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
                {a.age} years, {a.inputs.employment_type === "Not stated" ? "employment not stated" : String(a.inputs.employment_type).toLowerCase()}.{" "}
                <span className="tabular">
                  {money(a.inputs.loan_amount as number)} loan on a {money(a.inputs.asset_cost as number)} vehicle (
                  {ltv(a.inputs.loan_amount as number, a.inputs.asset_cost as number).toFixed(1)}% LTV)
                </span>
              </p>
            </div>
            <ButtonLink href={`/applicants/${a.id}/edit`} variant="secondary">
              <Pencil size={16} aria-hidden /> Edit applicant
            </ButtonLink>
          </header>

          <div className="grid gap-6 md:grid-cols-2">
            <DecisionCard title="Traditional" approved={a.traditional.approved} bureauScore={a.inputs.bureau_score as number | null}>
              <WhyNote system="Traditional" approved={a.traditional.approved} why={a.traditional.why} />
            </DecisionCard>
            <DecisionCard title="CreditSaathi" approved={a.creditsaathi.approved} score={a.creditsaathi.score} highlight>
              <WhyNote system="CreditSaathi" approved={a.creditsaathi.approved} why={a.creditsaathi.why as Why} />
            </DecisionCard>
          </div>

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
