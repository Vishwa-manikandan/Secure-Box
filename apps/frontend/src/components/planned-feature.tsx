import { Circle } from "lucide-react";
import type { LucideIcon } from "lucide-react";

import { EmptyState } from "@/components/ui/empty-state";
import { cn } from "@/lib/utils";

export function PlannedFeature({
  icon,
  title,
  description,
  points,
  action,
  note,
  className,
}: {
  icon: LucideIcon;
  title: string;
  description: string;
  points?: string[];
  action?: React.ReactNode;
  note?: string;
  className?: string;
}) {
  return (
    <div className={cn("overflow-hidden rounded-lg border border-border bg-surface", className)}>
      <EmptyState icon={icon} title={title} description={description} action={action} />
      {points && points.length > 0 ? (
        <div className="grid gap-x-6 gap-y-2 border-t border-border px-5 py-4 sm:grid-cols-2">
          {points.map((point) => (
            <div key={point} className="flex items-start gap-2 text-[11px] leading-4 text-muted-foreground">
              <Circle className="mt-1.5 h-1 w-1 shrink-0 fill-current text-muted-foreground/50" aria-hidden />
              {point}
            </div>
          ))}
        </div>
      ) : null}
      {note ? (
        <p className="border-t border-border px-5 py-2.5 text-[10px] leading-4 text-muted-foreground/80">
          {note}
        </p>
      ) : null}
    </div>
  );
}
