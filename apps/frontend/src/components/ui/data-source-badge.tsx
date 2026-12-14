import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";

export type DataSource = "live" | "sample" | "planned";

export function DataSourceBadge({
  kind,
  className,
}: {
  kind: DataSource;
  className?: string;
}) {
  if (kind === "live") {
    return (
      <Badge variant="success" className={cn("gap-1.5", className)}>
        <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" aria-hidden />
        Live data
      </Badge>
    );
  }
  if (kind === "sample") {
    return (
      <Badge variant="sample" className={className}>
        Sample data
      </Badge>
    );
  }
  return (
    <Badge variant="outline" className={className}>
      Planned
    </Badge>
  );
}
