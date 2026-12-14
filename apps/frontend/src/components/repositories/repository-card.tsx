import { FolderGit2, GitBranch } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import type { DemoRepository } from "@/lib/demo-data";
import { cn } from "@/lib/utils";

export function RepositoryCard({
  repository,
  sample = true,
  className,
}: {
  repository: DemoRepository;
  sample?: boolean;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "flex h-[154px] flex-col justify-between rounded-lg border border-border bg-surface p-4",
        className,
      )}
    >
      <div>
        <div className="flex items-start justify-between gap-2">
          <div className="flex min-w-0 items-center gap-2">
            <span className="grid h-7 w-7 shrink-0 place-items-center rounded border border-border bg-white/[0.03] text-muted-foreground">
              <FolderGit2 className="h-3.5 w-3.5" aria-hidden strokeWidth={1.75} />
            </span>
            <div className="min-w-0">
              <p className="truncate text-[12.5px] font-medium text-foreground">
                {repository.name}
              </p>
              <p className="text-[10px] text-muted-foreground">{repository.language}</p>
            </div>
          </div>
          {sample ? <Badge variant="sample">Sample</Badge> : null}
        </div>
        <p className="mt-2 line-clamp-1 text-[11px] text-muted-foreground">
          {repository.description}
        </p>
      </div>

      <div>
        <div className="flex items-center gap-3 border-t border-border/60 pt-2.5 text-[10.5px] text-muted-foreground">
          <span className="flex min-w-0 items-center gap-1">
            <GitBranch className="h-3 w-3 shrink-0" aria-hidden />
            <span className="truncate font-mono">{repository.branch}</span>
          </span>
          <span className="ml-auto shrink-0">{repository.lastScan}</span>
        </div>
        <div className="mt-2 flex items-center justify-between gap-2">
          <span className="flex items-center gap-1.5 text-[11px]">
            <span className={repository.critical > 0 ? "text-severity-critical" : "text-muted-foreground"}>
              {repository.findings} findings
            </span>
            {repository.critical > 0 ? (
              <Badge variant="danger">{repository.critical} critical</Badge>
            ) : null}
          </span>
          <span className="text-[10px] text-muted-foreground/70">Preview only</span>
        </div>
      </div>
    </div>
  );
}
