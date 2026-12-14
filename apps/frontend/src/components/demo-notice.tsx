import { Info } from "lucide-react";

import { cn } from "@/lib/utils";

export function DemoNotice({
  children,
  className,
}: {
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <div
      role="note"
      className={cn(
        "flex items-start gap-2.5 rounded-md border border-dashed border-border bg-white/[0.02] px-3 py-2.5 text-[11px] leading-4 text-muted-foreground",
        className,
      )}
    >
      <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-muted-foreground" aria-hidden />
      <p>{children}</p>
    </div>
  );
}
