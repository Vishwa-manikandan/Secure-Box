import type { LucideIcon } from "lucide-react";

import { cn } from "@/lib/utils";

type Tone = "default" | "critical" | "high" | "medium" | "low" | "success";

const TONE_VALUE: Record<Tone, string> = {
  default: "text-foreground",
  critical: "text-severity-critical",
  high: "text-severity-high",
  medium: "text-severity-medium",
  low: "text-severity-low",
  success: "text-primary",
};

const TONE_ICON: Record<Tone, string> = {
  default: "text-muted-foreground",
  critical: "text-severity-critical",
  high: "text-severity-high",
  medium: "text-severity-medium",
  low: "text-severity-low",
  success: "text-primary",
};

export function SecurityMetric({
  label,
  value,
  hint,
  icon: Icon,
  tone = "default",
  className,
}: {
  label: string;
  value: React.ReactNode;
  hint?: React.ReactNode;
  icon?: LucideIcon;
  tone?: Tone;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "flex min-h-[104px] flex-col justify-between gap-3 rounded-lg border border-border bg-surface p-4",
        className,
      )}
    >
      <div className="flex items-start justify-between gap-2">
        <span className="text-[10px] font-medium uppercase tracking-label text-muted-foreground">
          {label}
        </span>
        {Icon ? (
          <Icon
            className={cn("h-3.5 w-3.5 shrink-0", TONE_ICON[tone])}
            aria-hidden
            strokeWidth={1.75}
          />
        ) : null}
      </div>
      <div>
        <p
          className={cn(
            "font-mono text-[26px] font-medium leading-none tracking-tight tabular-nums",
            TONE_VALUE[tone],
          )}
        >
          {value}
        </p>
        {hint ? (
          <p className="mt-2 text-[10.5px] leading-4 text-muted-foreground">{hint}</p>
        ) : null}
      </div>
    </div>
  );
}
