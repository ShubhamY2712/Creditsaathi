// Formatting rules: README 7.5.

const inr = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 });

export const money = (n: number) => inr.format(n);

export const months = (m: number) => {
  const y = Math.floor(m / 12);
  const r = m % 12;
  if (!y) return `${r} mo`;
  return r ? `${y} yr ${r} mo` : `${y} yr`;
};

export const date = (iso: string) =>
  new Date(iso).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });

export const ltv = (loan: number, asset: number) => (asset > 0 ? (loan / asset) * 100 : 0);

export const xOfN = (x: number, n: number) => `${x} of ${n}`;
