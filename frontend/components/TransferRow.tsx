"use client";

import { ChevronDown } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import type { TransferRow as Row } from "@/lib/api";
import DecisionBadge from "./DecisionBadge";
import WhyNote from "./WhyNote";

function Cell({ label, approved, score }: { label: string; approved: boolean; score?: number }) {
  return (
    <div>
      <p className="text-[14px] text-muted">{label}</p>
      <p className="mt-1 flex items-center gap-2">
        <DecisionBadge approved={approved} size="sm" />
        {score !== undefined && <span className="tabular text-[15px]">{score}</span>}
      </p>
    </div>
  );
}

/** Three decisions for one self-employed applicant; expands to the three notes. */
export default function TransferRow({ row }: { row: Row }) {
  const [open, setOpen] = useState(false);
  return (
    <li className="rounded-lg border border-border">
      <div className="grid items-center gap-4 p-5 md:grid-cols-[1.4fr_1fr_1fr_1fr_auto]">
        <Link href={`/applicants/${row.id}`} className="text-[16px] font-semibold hover:underline">
          {row.name_tag}
        </Link>
        <Cell label="Traditional" approved={row.traditional.approved} />
        <Cell label="500 self-employed only" approved={row.se_only.approved} score={row.se_only.score} />
        <Cell label="With transfer" approved={row.with_transfer.approved} score={row.with_transfer.score} />
        <button
          type="button"
          onClick={() => setOpen(!open)}
          aria-expanded={open}
          className="flex items-center gap-1 text-[14px] text-secondary hover:underline"
        >
          {open ? "Hide reasons" : "Show reasons"}
          <ChevronDown size={16} className={open ? "rotate-180" : ""} aria-hidden />
        </button>
      </div>
      {open && (
        <div className="grid gap-6 border-t border-border bg-card p-5 md:grid-cols-3">
          <WhyNote system="Traditional" approved={row.traditional.approved} why={row.traditional.why} />
          <WhyNote system="the self-employed-only model" approved={row.se_only.approved} why={row.se_only.why} />
          <WhyNote system="the transfer model" approved={row.with_transfer.approved} why={row.with_transfer.why} />
        </div>
      )}
    </li>
  );
}
