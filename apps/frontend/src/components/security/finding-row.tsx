import { ChevronDown } from "lucide-react";

import { SeverityIndicator } from "@/components/security/severity-indicator";
import type { Finding } from "@/lib/api";
import { cn } from "@/lib/utils";

export function FindingRow({
  finding,
  expanded,
  onToggle,
  panelId,
}: {
  finding: Finding;
  expanded: boolean;
  onToggle: () => void;
  panelId: string;
}) {
  return (
    <li className="border-b border-border/60 last:border-b-0">
      <button
        type="button"
        onClick={onToggle}
        aria-expanded={expanded}
        aria-controls={panelId}
        className="grid w-full grid-cols-[78px_minmax(0,1fr)_18px] items-center gap-3 px-3.5 py-3 text-left transition-colors hover:bg-white/[0.025] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/60 focus-visible:ring-inset"
      >
        <SeverityIndicator severity={finding.severity} />
        <span className="min-w-0">
          <span className="flex items-baseline gap-2">
            <span className="truncate text-[12.5px] font-medium text-foreground">
              {finding.title}
            </span>
            <span className="hidden shrink-0 font-mono text-[10px] text-muted-foreground lg:inline">
              {finding.rule_id}
            </span>
          </span>
          <span className="mt-0.5 flex items-center gap-1.5 font-mono text-[10.5px] text-muted-foreground">
            <span className="truncate">
              {finding.path}:{finding.line}:{finding.column}
            </span>
            {finding.cwe ? (
              <>
                <span aria-hidden className="text-border">
                  ·
                </span>
                <span>{finding.cwe}</span>
              </>
            ) : null}
          </span>
        </span>
        <ChevronDown
          className={cn(
            "h-3.5 w-3.5 text-muted-foreground transition-transform duration-150",
            expanded && "rotate-180",
          )}
          aria-hidden
        />
      </button>

      {expanded ? (
        <div id={panelId} className="border-t border-border/60 bg-black/20 px-3.5 py-3">
          <pre className="overflow-x-auto rounded border border-border/60 bg-background/60 px-3 py-2 font-mono text-[11px] leading-5 text-muted-foreground">
            {finding.snippet}
          </pre>
          <div className="mt-2.5">
            <p className="text-[9.5px] font-medium uppercase tracking-label text-muted-foreground">
              Remediation
            </p>
            <p className="mt-1 text-[11.5px] leading-5 text-muted-foreground">
              {finding.remediation}
            </p>
          </div>
          <div className="mt-2 flex flex-wrap gap-x-3 gap-y-1 font-mono text-[10px] text-muted-foreground/70">
            <span>{finding.rule_id}</span>
            <span>{finding.category}</span>
            <span>{finding.cwe ?? "No CWE"}</span>
            <span>{finding.confidence}% confidence</span>
          </div>
        </div>
      ) : null}
    </li>
  );
}
