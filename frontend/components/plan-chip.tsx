"use client";

export function PlanChip({ plan, className = "" }: { plan?: string | null; className?: string }) {
  const member = (plan || "free") === "member";
  return (
    <a className={`plan-chip${member ? " is-member" : ""}${className ? ` ${className}` : ""}`} href="/planos">
      {member ? "Membro" : "Free"}
    </a>
  );
}
