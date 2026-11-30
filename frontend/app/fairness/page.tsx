"use client";

import { useState } from "react";
import CountTable from "@/components/CountTable";
import GroupDrilldown from "@/components/GroupDrilldown";
import { PageHeader, QueryState } from "@/components/ui";
import { useFairness } from "@/lib/api";

export default function FairnessPage() {
  const q = useFairness();
  const [open, setOpen] = useState<string | null>(null);
  const groups = q.data?.groups ?? [];
  const selected = groups.find((g) => g.key === open);

  return (
    <>
      <PageHeader
        title="Fairness audit"
        intro="Approvals by group for every applicant entered. One applicant can be in several groups. Select a group to see its applicants."
      />
      <p className="mb-6 rounded-md border-l-[3px] border-accent bg-card px-4 py-3 text-[15px]">
        CreditSaathi never uses age, state, gender or homemaker status to decide. They are used only for this check.
      </p>
      <QueryState q={q}>
        <CountTable
          rows={groups.map((g) => ({
            key: g.key,
            n: g.count,
            traditional: g.traditional_approved,
            creditsaathi: g.creditsaathi_approved,
            label: (
              <button
                type="button"
                onClick={() => setOpen(open === g.key ? null : g.key)}
                aria-expanded={open === g.key}
                className={`text-left text-secondary hover:underline ${open === g.key ? "font-semibold" : ""}`}
              >
                {g.label}
              </button>
            ),
          }))}
        />
        {selected && <GroupDrilldown group={selected} />}
      </QueryState>
    </>
  );
}
