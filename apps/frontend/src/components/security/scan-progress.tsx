import { cn } from "@/lib/utils";

type Tone = "success" | "warning" | "danger" | "muted";

const TONE_CLASS: Record<Tone, string> = {
  success: "bg-primary",
  warning: "bg-severity-medium",
  danger: "bg-severity-critical",
  muted: "bg-muted-foreground",
};

export function ScanProgress({
  label,
  value,
  detail,
  tone = "success",
  className,
}: {
  label: string;
  value: number;
  detail?: React.ReactNode;
  tone?: Tone;
  className?: string;
}) {
  const clamped = Math.max(0, Math.min(100, Math.round(value)));

  return (
    <div className={className}>
      <div className="flex items-center justify-between gap-3">
        <span className="text-[11px] font-medium text-foreground">{label}</span>
        <span className="font-mono text-[10.5px] tabular-nums text-muted-foreground">
          {clamped}%
        </span>
      </div>
      <div
        role="progressbar"
        aria-label={label}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={clamped}
        className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-white/[0.07]"
      >
        <div
          className={cn("h-full rounded-full transition-[width] duration-300", TONE_CLASS[tone])}
          style={{ width: `${clamped}%` }}
        />
      </div>
      {detail ? (
        <p className="mt-2 text-[10.5px] leading-4 text-muted-foreground">{detail}</p>
      ) : null}
    </div>
  );
}
