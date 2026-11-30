"use client";

import Link from "next/link";
import { useRef, useState } from "react";
import { type Applicant, useDeleteApplicant } from "@/lib/api";
import { money } from "@/lib/format";
import DecisionBadge from "./DecisionBadge";
import { Button, ErrorNote } from "./ui";

export function GroupTags({ groups }: { groups: string[] }) {
  return (
    <span className="mt-1 flex flex-wrap gap-1">
      {groups.map((g) => (
        <span key={g} className="rounded-full border border-border px-2 py-px text-[12px] text-muted">
          {g}
        </span>
      ))}
    </span>
  );
}

export default function ApplicantTable({ rows }: { rows: Applicant[] }) {
  const del = useDeleteApplicant();
  const dialog = useRef<HTMLDialogElement>(null);
  const [target, setTarget] = useState<Applicant | null>(null);

  const ask = (a: Applicant) => {
    setTarget(a);
    del.reset();
    dialog.current?.showModal();
  };
  const confirm = () =>
    target && del.mutate(target.id, { onSuccess: () => dialog.current?.close() });

  return (
    <>
      <div className="overflow-x-auto rounded-lg border border-border">
        <table className="w-full text-left text-[15px]">
          <thead className="bg-card text-[14px] text-muted">
            <tr>
              <th className="px-4 py-3 font-medium">Applicant</th>
              <th className="px-4 py-3 font-medium">Loan</th>
              <th className="px-4 py-3 font-medium">Traditional</th>
              <th className="px-4 py-3 font-medium">CreditSaathi</th>
              <th className="px-4 py-3 font-medium"><span className="sr-only">Actions</span></th>
            </tr>
          </thead>
          <tbody>
            {rows.map((a) => (
              <tr key={a.id} className="border-t border-border align-top">
                <td className="px-4 py-3">
                  <Link href={`/applicants/${a.id}`} className="font-medium hover:underline">
                    {a.name_tag}
                  </Link>
                  <GroupTags groups={a.groups} />
                </td>
                <td className="px-4 py-3">
                  <span className="tabular block">{money(a.inputs.loan_amount as number)}</span>
                  <span className="text-[13px] text-muted">{String(a.inputs.loan_type)}</span>
                </td>
                <td className="px-4 py-3"><DecisionBadge approved={a.traditional.approved} size="sm" /></td>
                <td className="px-4 py-3">
                  <span className="flex items-center gap-2">
                    <DecisionBadge approved={a.creditsaathi.approved} size="sm" />
                    <span className="tabular text-[14px] text-muted">{a.creditsaathi.score}</span>
                  </span>
                </td>
                <td className="whitespace-nowrap px-4 py-3 text-right text-[14px]">
                  <Link href={`/applicants/${a.id}`} className="text-secondary hover:underline">Open</Link>
                  <Link href={`/applicants/${a.id}/edit`} className="ml-4 text-secondary hover:underline">Edit</Link>
                  <button type="button" onClick={() => ask(a)} className="ml-4 text-declined hover:underline">
                    Delete
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <dialog ref={dialog} className="m-auto w-[420px] rounded-lg border border-border p-6 backdrop:bg-black/30">
        <h2 className="text-[20px] font-semibold">Delete {target?.name_tag}?</h2>
        <p className="mt-2 text-[15px]">Their details and both decisions will be removed from every page.</p>
        {del.error && <div className="mt-4"><ErrorNote>{del.error.message}</ErrorNote></div>}
        <div className="mt-6 flex justify-end gap-3">
          <Button variant="secondary" type="button" onClick={() => dialog.current?.close()}>Cancel</Button>
          <Button variant="danger" type="button" onClick={confirm} disabled={del.isPending}>
            {del.isPending ? "Deleting…" : "Delete applicant"}
          </Button>
        </div>
      </dialog>
    </>
  );
}
