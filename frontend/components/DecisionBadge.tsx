import { Check, X } from "lucide-react";

export default function DecisionBadge({ approved, size = "md" }: { approved: boolean; size?: "sm" | "md" }) {
  const Icon = approved ? Check : X;
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full font-medium ${
        size === "sm" ? "px-2 py-0.5 text-[13px]" : "px-3 py-1 text-[14px]"
      } ${approved ? "bg-approved-bg text-approved" : "bg-declined-bg text-declined"}`}
    >
      <Icon size={size === "sm" ? 13 : 15} strokeWidth={2.5} aria-hidden />
      {approved ? "Approved" : "Declined"}
    </span>
  );
}
