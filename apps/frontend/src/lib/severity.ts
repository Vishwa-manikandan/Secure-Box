import type { Severity } from "@/lib/api";

export const SEVERITY_ORDER: Severity[] = ["critical", "high", "medium", "low", "info"];

export const SEVERITY_META: Record<
  Severity,
  { label: string; dot: string; text: string; surface: string; border: string; bar: string }
> = {
  critical: {
    label: "Critical",
    dot: "bg-severity-critical",
    text: "text-severity-critical",
    surface: "bg-severity-critical/10",
    border: "border-severity-critical/25",
    bar: "bg-severity-critical",
  },
  high: {
    label: "High",
    dot: "bg-severity-high",
    text: "text-severity-high",
    surface: "bg-severity-high/10",
    border: "border-severity-high/25",
    bar: "bg-severity-high",
  },
  medium: {
    label: "Medium",
    dot: "bg-severity-medium",
    text: "text-severity-medium",
    surface: "bg-severity-medium/10",
    border: "border-severity-medium/25",
    bar: "bg-severity-medium",
  },
  low: {
    label: "Low",
    dot: "bg-severity-low",
    text: "text-severity-low",
    surface: "bg-severity-low/10",
    border: "border-severity-low/25",
    bar: "bg-severity-low",
  },
  info: {
    label: "Info",
    dot: "bg-severity-info",
    text: "text-severity-info",
    surface: "bg-severity-info/10",
    border: "border-severity-info/25",
    bar: "bg-severity-info",
  },
};

export function severityCount(
  counts: Record<string, number>,
  severity: Severity,
): number {
  return counts[severity] ?? 0;
}

export function totalFindings(counts: Record<string, number>): number {
  return Object.values(counts).reduce((total, value) => total + value, 0);
}
