"use client";

import { ArrowLeftRight, LayoutGrid, Scale, UserPlus, Users } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useHealth } from "@/lib/api";

const NAV = [
  { href: "/", label: "Enter applicant", icon: UserPlus },
  { href: "/applicants", label: "Saved applicants", icon: Users },
  { href: "/overview", label: "Overview", icon: LayoutGrid },
  { href: "/fairness", label: "Fairness audit", icon: Scale },
  { href: "/transfer", label: "Transfer learning", icon: ArrowLeftRight },
];

export default function Sidebar() {
  const path = usePathname();
  const health = useHealth();
  const active = (href: string) => (href === "/" ? path === "/" : path.startsWith(href));

  return (
    <aside className="flex shrink-0 flex-col border-b border-border bg-card px-4 py-4 md:sticky md:top-0 md:h-screen md:w-60 md:border-b-0 md:border-r md:py-6">
      <Link href="/" className="block px-2">
        <span className="block text-[22px] font-semibold leading-tight text-primary">CreditSaathi</span>
        <span className="block text-[13px] text-text">Fair credit for every Indian</span>
      </Link>

      <nav className="mt-3 flex gap-1 overflow-x-auto md:mt-8 md:flex-col" aria-label="Main">
        {NAV.map(({ href, label, icon: Icon }) => (
          <Link
            key={href}
            href={href}
            aria-current={active(href) ? "page" : undefined}
            className={`flex shrink-0 items-center gap-3 rounded-md px-3 py-2 text-[15px] ${
              active(href) ? "bg-primary font-medium text-white" : "text-text hover:bg-border/60"
            }`}
          >
            <Icon size={18} aria-hidden />
            {label}
          </Link>
        ))}
      </nav>

      <p className="mt-auto hidden px-2 text-[13px] text-muted md:block">
        {health.data ? health.data.model_name : health.isError ? "Scoring server offline" : "Connecting…"}
      </p>
    </aside>
  );
}
