import { xOfN } from "@/lib/format";

export type CountRow = { key: string; label: React.ReactNode; n: number; traditional: number; creditsaathi: number };

/** "X of N" totals for Traditional vs CreditSaathi. A gold bar marks how far CreditSaathi reaches. */
export default function CountTable({ rows, firstColumn = "Group" }: { rows: CountRow[]; firstColumn?: string }) {
  return (
    <div className="overflow-x-auto rounded-lg border border-border">
      <table className="w-full text-left text-[15px]">
        <thead className="bg-card text-[14px] text-muted">
          <tr>
            <th className="px-4 py-3 font-medium">{firstColumn}</th>
            <th className="px-4 py-3 text-right font-medium">Number</th>
            <th className="px-4 py-3 font-medium">Traditional approved</th>
            <th className="px-4 py-3 font-medium">CreditSaathi approved</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.key} className="border-t border-border">
              <td className="px-4 py-3">{r.label}</td>
              <td className="tabular px-4 py-3 text-right">{r.n}</td>
              <td className="px-4 py-3"><Share x={r.traditional} n={r.n} tone="bg-muted/40" /></td>
              <td className="px-4 py-3"><Share x={r.creditsaathi} n={r.n} tone="bg-accent" /></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Share({ x, n, tone }: { x: number; n: number; tone: string }) {
  return (
    <span className="flex items-center gap-3">
      <span className="tabular w-16 shrink-0">{xOfN(x, n)}</span>
      <span className="hidden h-1.5 w-28 rounded-full bg-border/60 sm:block" aria-hidden>
        <span className={`block h-full rounded-full ${tone}`} style={{ width: n ? `${(x / n) * 100}%` : 0 }} />
      </span>
    </span>
  );
}
