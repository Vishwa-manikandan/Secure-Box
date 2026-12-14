import type { Severity } from "@/lib/api";
import { SEVERITY_META } from "@/lib/severity";
import { cn } from "@/lib/utils";

export function SeverityIndicator({
  severity,
  className,
  dotOnly = false,
}: {
  severity: Severity;
  className?: string;
  dotOnly?: boolean;
}) {
  const meta = SEVERITY_META[severity];

  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 text-[10.5px] font-medium",
        meta.text,
        className,
      )}
    >
      <span className={cn("h-1.5 w-1.5 shrink-0 rounded-full", meta.dot)} aria-hidden />
      {dotOnly ? <span className="sr-only">{meta.label}</span> : meta.label}
    </span>
  );
}
