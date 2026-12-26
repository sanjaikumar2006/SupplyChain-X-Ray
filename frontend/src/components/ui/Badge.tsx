import React from "react";

interface BadgeProps {
  label: string;
  variant?: "low" | "medium" | "high" | "critical" | "neutral" | "info" | "synthetic" | "imported";
}

const STYLES: Record<NonNullable<BadgeProps["variant"]>, string> = {
  low: "bg-green-50 text-green-700 border-green-200 dark:bg-green-950/50 dark:text-green-400 dark:border-green-800",
  medium: "bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-950/50 dark:text-amber-400 dark:border-amber-800",
  high: "bg-orange-50 text-orange-700 border-orange-200 dark:bg-orange-950/50 dark:text-orange-400 dark:border-orange-800",
  critical: "bg-red-50 text-red-700 border-red-200 dark:bg-red-950/50 dark:text-red-400 dark:border-red-800",
  neutral: "bg-slate-100 text-slate-700 border-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700",
  info: "bg-blue-50 text-blue-700 border-blue-200 dark:bg-blue-950/50 dark:text-blue-400 dark:border-blue-800",
  synthetic: "bg-cyan-50 text-cyan-700 border-cyan-200 dark:bg-cyan-950/50 dark:text-cyan-300 dark:border-cyan-800",
  imported: "bg-indigo-50 text-indigo-700 border-indigo-200 dark:bg-indigo-950/50 dark:text-indigo-300 dark:border-indigo-800",
};

export function riskVariant(category?: string | null): BadgeProps["variant"] {
  if (!category) return "neutral";
  const c = category.toLowerCase();
  if (c.includes("critical")) return "critical";
  if (c.includes("high")) return "high";
  if (c.includes("medium")) return "medium";
  if (c.includes("low")) return "low";
  return "neutral";
}

export const Badge: React.FC<BadgeProps> = ({ label, variant = "neutral" }) => (
  <span className={`inline-flex items-center px-2 py-0.5 rounded-md text-xs font-medium border ${STYLES[variant]}`}>
    {label}
  </span>
);
