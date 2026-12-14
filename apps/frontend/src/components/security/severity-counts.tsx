import { SEVERITY_META, SEVERITY_ORDER } from "@/lib/severity";
import { cn } from "@/lib/utils";

export function SeverityCounts({
  counts,
  showZero = false,
  className,
}: {
  counts: Record<string, number>;
  showZero?: boolean;
  className?: string;
}) {
  const entries = SEVERITY_ORDER.map((severity) => ({
    severity,
    count: counts[severity] ?? 0,
    meta: SEVERITY_META[severity],
  })).filter((entry) => showZero || entry.count > 0);

  if (entries.length === 0) {
    return <span className={cn("font-mono text-[10px] text-muted-foreground", className)}>—</span>;
  }

  return (
    <span className={cn("inline-flex items-center gap-2.5", className)}>
      {entries.map((entry) => (
        <span
          key={entry.severity}
          className="inline-flex items-center gap-1 font-mono text-[10px] tabular-nums text-muted-foreground"
          title={`${entry.meta.label}: ${entry.count}`}
        >
          <span
            aria-hidden
            className={cn("h-1.5 w-1.5 rounded-full", entry.meta.dot)}
          />
          {entry.count}
        </span>
      ))}
    </span>
  );
}
