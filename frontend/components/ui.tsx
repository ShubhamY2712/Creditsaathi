import Link from "next/link";

export function PageHeader({ title, intro, action }: { title: string; intro?: string; action?: React.ReactNode }) {
  return (
    <header className="mb-8 flex flex-wrap items-end justify-between gap-4">
      <div>
        <h1 className="text-[28px] font-semibold leading-tight">{title}</h1>
        {intro && <p className="mt-1 max-w-[70ch] text-muted">{intro}</p>}
      </div>
      {action}
    </header>
  );
}

const BTN = {
  primary: "bg-primary text-white hover:bg-[#741818]",
  secondary: "border border-border bg-page text-text hover:bg-card",
  danger: "bg-declined text-white hover:bg-[#9a1e14]",
};

export function Button({
  variant = "primary",
  className = "",
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & { variant?: keyof typeof BTN }) {
  return (
    <button
      className={`inline-flex items-center justify-center gap-2 rounded-md px-4 py-2 text-[15px] font-medium disabled:opacity-50 ${BTN[variant]} ${className}`}
      {...props}
    />
  );
}

export function ButtonLink({
  href,
  variant = "primary",
  children,
}: {
  href: string;
  variant?: keyof typeof BTN;
  children: React.ReactNode;
}) {
  return (
    <Link
      href={href}
      className={`inline-flex items-center gap-2 rounded-md px-4 py-2 text-[15px] font-medium ${BTN[variant]}`}
    >
      {children}
    </Link>
  );
}

export function Card({ children, className = "" }: { children: React.ReactNode; className?: string }) {
  return <section className={`rounded-lg border border-border bg-page ${className}`}>{children}</section>;
}

export function ErrorNote({ children }: { children: React.ReactNode }) {
  return (
    <p role="alert" className="rounded-md border border-declined/30 bg-declined-bg px-4 py-3 text-[15px] text-declined">
      {children}
    </p>
  );
}

export function Loading() {
  return <p className="text-muted">Loading…</p>;
}

export function Empty({ children }: { children: React.ReactNode }) {
  return (
    <div className="rounded-lg border border-dashed border-border px-6 py-10 text-center text-muted">{children}</div>
  );
}

/** Pages that load data share these three states. */
export function QueryState({ q, children }: { q: { isLoading: boolean; error: Error | null }; children: React.ReactNode }) {
  if (q.isLoading) return <Loading />;
  if (q.error) return <ErrorNote>{q.error.message}</ErrorNote>;
  return <>{children}</>;
}
