"use client";

import Link from "next/link";
import { type Group, type Why, useApplicants } from "@/lib/api";
import DecisionBadge from "./DecisionBadge";
import { QueryState } from "./ui";
import WhyNote from "./WhyNote";

/** Applicants in one fairness group, with both decisions and notes. */
export default function GroupDrilldown({ group }: { group: Group }) {
  const q = useApplicants();
  const rows = (q.data ?? []).filter((a) => group.ids.includes(a.id));
  return (
    <section className="mt-8" aria-live="polite">
      <h2 className="text-[20px] font-semibold">{group.label}</h2>
      <QueryState q={q}>
        {rows.length === 0 ? (
          <p className="mt-2 text-muted">No applicants in this group yet.</p>
        ) : (
          <ul className="mt-4 space-y-4">
            {rows.map((a) => (
              <li key={a.id} className="rounded-lg border border-border p-5">
                <div className="flex flex-wrap items-baseline justify-between gap-2">
                  <Link href={`/applicants/${a.id}`} className="text-[16px] font-semibold hover:underline">
                    {a.name_tag}
                  </Link>
                  <span className="flex items-center gap-3 text-[14px]">
                    Traditional <DecisionBadge approved={a.traditional.approved} size="sm" />
                    CreditSaathi <DecisionBadge approved={a.creditsaathi.approved} size="sm" />
                  </span>
                </div>
                <div className="mt-4 grid gap-6 md:grid-cols-2">
                  <WhyNote system="Traditional" approved={a.traditional.approved} why={a.traditional.why} />
                  <WhyNote system="CreditSaathi" approved={a.creditsaathi.approved} why={a.creditsaathi.why as Why} />
                </div>
              </li>
            ))}
          </ul>
        )}
      </QueryState>
    </section>
  );
}
