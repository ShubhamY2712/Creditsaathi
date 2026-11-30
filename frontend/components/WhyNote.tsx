import type { Why } from "@/lib/api";

/** "Approved: score 794 is…" -> "Score 794 is…" (the heading already says approved/declined). */
const sentence = (s: string) => {
  const t = s.replace(/^(Approved|Declined): /, "");
  return t.charAt(0).toUpperCase() + t.slice(1);
};

function Reasons({ title, items, tone }: { title: string; items: string[]; tone: string }) {
  if (!items.length) return null;
  return (
    <>
      <h4 className={`mt-3 text-[14px] font-medium ${tone}`}>{title}</h4>
      <ul className="mt-1 list-disc space-y-0.5 pl-5 text-[15px]">
        {items.map((r) => (
          <li key={r}>{sentence(r)}</li>
        ))}
      </ul>
    </>
  );
}

/** Why one system decided as it did. Traditional gives one sentence; the models give a summary and two lists. */
export type Explain = { reasons: string[]; improve: string[] };

export default function WhyNote({ system, approved, why, explain }: {
  system: string; approved: boolean; why: Why | string; explain?: Explain;
}) {
  const reasons = explain?.reasons ?? [];
  return (
    <div>
      <h3 className="text-[15px] font-semibold">
        Why {system} {approved ? "approved" : "declined"}
      </h3>
      {reasons.length ? (
        <ul className="mt-1 list-disc space-y-0.5 pl-5 text-[15px]">
          {reasons.map((r) => <li key={r}>{r}</li>)}
        </ul>
      ) : (
        <p className="mt-1 text-[15px]">{sentence(typeof why === "string" ? why : why.summary)}</p>
      )}
      {typeof why !== "string" && (
        <>
          {explain && <h4 className="mt-4 text-[14px] font-semibold text-muted">Model detail</h4>}
          <Reasons title="What raised the score" items={why.raised_score} tone="text-approved" />
          <Reasons title="What lowered it" items={why.lowered_score} tone="text-declined" />
          {why.co_applicant && (
            <p className="mt-3 text-[15px]">
              Co-applicant scored as a borrower: <span className="tabular font-medium">{why.co_applicant.score}</span>
              {why.co_applicant.approved ? " (clears the line)" : " (below the line)"}
            </p>
          )}
          {why.guarantor && (
            <p className="mt-1 text-[15px]">
              Guarantor scored as a borrower: <span className="tabular font-medium">{why.guarantor.score}</span>
              {why.guarantor.approved ? " (clears the line)" : " (below the line)"}
            </p>
          )}
          {why.cash_flow && !explain && <p className="mt-2 text-[15px] text-muted">{why.cash_flow}</p>}
        </>
      )}
      {explain && explain.improve.length > 0 && (
        <>
          <h4 className="mt-4 text-[14px] font-semibold text-secondary">How to improve the chances</h4>
          <ul className="mt-1 list-disc space-y-0.5 pl-5 text-[15px]">
            {explain.improve.map((t) => <li key={t}>{t}</li>)}
          </ul>
        </>
      )}
    </div>
  );
}
