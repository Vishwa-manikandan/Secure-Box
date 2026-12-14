import { cn } from "@/lib/utils";

export function SectionHeader({
  title,
  description,
  action,
  className,
  id,
}: {
  title: string;
  description?: string;
  action?: React.ReactNode;
  className?: string;
  id?: string;
}) {
  return (
    <div className={cn("flex flex-wrap items-start justify-between gap-2", className)}>
      <div>
        <h2 id={id} className="text-[13px] font-semibold tracking-tight text-foreground">
          {title}
        </h2>
        {description ? (
          <p className="mt-0.5 text-[11px] leading-4 text-muted-foreground">{description}</p>
        ) : null}
      </div>
      {action ? <div className="flex items-center gap-2">{action}</div> : null}
    </div>
  );
}
