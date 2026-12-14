import { Badge } from "@/components/ui/badge";

const STATUS: Record<string, { label: string; variant: "success" | "danger" | "info" | "outline" }> = {
  queued: { label: "Queued", variant: "outline" },
  running: { label: "Running", variant: "info" },
  completed: { label: "Completed", variant: "success" },
  failed: { label: "Failed", variant: "danger" },
  cancelled: { label: "Cancelled", variant: "outline" },
};

export function StatusBadge({ status }: { status: string }) {
  const meta = STATUS[status] ?? { label: status, variant: "outline" as const };
  return (
    <Badge variant={meta.variant} className="gap-1.5">
      <span aria-hidden className="h-1 w-1 rounded-full bg-current" />
      {meta.label}
    </Badge>
  );
}
