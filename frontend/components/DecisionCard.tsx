import DecisionBadge from "./DecisionBadge";

/** One system's result. The CreditSaathi card carries the gold bar and indigo heading (README 8.3). */
export default function DecisionCard({
  title,
  approved,
  score,
  bureauScore,
  highlight = false,
  children,
}: {
  title: string;
  approved: boolean;
  score?: number;
  bureauScore?: number | null;
  highlight?: boolean;
  children?: React.ReactNode;
}) {
  return (
    <section
      className={`rounded-lg border border-border p-6 ${highlight ? "border-t-[3px] border-t-accent bg-card" : "bg-page"}`}
    >
      <h2 className={`text-[20px] font-semibold ${highlight ? "text-secondary" : "text-text"}`}>{title}</h2>
      {score !== undefined ? (
        <p className="tabular mt-3 text-secondary">
          <span className="text-[48px] font-semibold leading-none">{score}</span>
          <span className="ml-1 text-[16px] text-muted">/ 900</span>
        </p>
      ) : (
        <p className="tabular mt-3">
          {bureauScore != null ? (
            <>
              <span className="text-[48px] font-semibold leading-none">{bureauScore}</span>
              <span className="ml-2 text-[16px] text-muted">bureau score</span>
            </>
          ) : (
            <span className="inline-block py-2 text-[28px] font-semibold leading-none text-muted">No bureau score</span>
          )}
        </p>
      )}
      <div className="mt-4">
        <DecisionBadge approved={approved} />
      </div>
      {children && <div className="mt-5 border-t border-border pt-5">{children}</div>}
    </section>
  );
}
