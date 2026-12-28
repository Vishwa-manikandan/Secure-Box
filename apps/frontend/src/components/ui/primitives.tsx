import type { LucideIcon } from "lucide-react";

import {
  SEVERITIES,
  type FixStatus,
  type ScanStatus,
  type Severity,
  type SeverityCounts,
} from "@/lib/api";
import { cn } from "@/lib/utils";

const TONES = {
  green: "bg-emerald-100 text-emerald-900 [--dot:#059669]",
  blue: "bg-blue-100 text-blue-900 [--dot:#2563eb]",
  orange: "bg-orange-100 text-orange-900 [--dot:#ea580c]",
  amber: "bg-amber-100 text-amber-900 [--dot:#d97706]",
  purple: "bg-fuchsia-100 text-fuchsia-900 [--dot:#c026d3]",
  red: "bg-red-100 text-red-900 [--dot:#dc2626]",
  gray: "bg-fill text-ink-soft [--dot:#85878e]",
} as const;
export type Tone = keyof typeof TONES;

export function Pill({
  tone = "gray",
  className,
  children,
}: {
  tone?: Tone;
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <span
      className={cn(
        "inline-flex h-7 shrink-0 items-center gap-1.5 rounded-full px-3 text-xs font-medium",
        TONES[tone],
        className,
      )}
    >
      <span aria-hidden className="h-1.5 w-1.5 rounded-full bg-[var(--dot)]" />
      {children}
    </span>
  );
}

const SEVERITY: Record<Severity, { label: string; tone: Tone }> = {
  critical: { label: "Critical", tone: "red" },
  high: { label: "High", tone: "orange" },
  medium: { label: "Medium", tone: "amber" },
  low: { label: "Low", tone: "blue" },
  info: { label: "Info", tone: "gray" },
};

export const SEVERITY_DOT: Record<Severity, string> = {
  critical: "bg-red-600",
  high: "bg-orange-600",
  medium: "bg-amber-500",
  low: "bg-blue-600",
  info: "bg-[#85878e]",
};

export function SeverityPill({ severity }: { severity: Severity }) {
  return <Pill tone={SEVERITY[severity].tone}>{SEVERITY[severity].label}</Pill>;
}

export function SeveritySummary({ counts }: { counts: SeverityCounts }) {
  const present = SEVERITIES.filter((severity) => (counts[severity] ?? 0) > 0);
  if (present.length === 0) {
    return (
      <span className="flex">
        <Pill tone="green">Clear</Pill>
      </span>
    );
  }
  return (
    <span className="flex flex-wrap gap-1.5">
      {present.slice(0, 3).map((severity) => (
        <Pill key={severity} tone={SEVERITY[severity].tone}>
          {counts[severity]?.toLocaleString("en")} {SEVERITY[severity].label.toLowerCase()}
        </Pill>
      ))}
    </span>
  );
}

const SCAN: Record<ScanStatus, { label: string; tone: Tone }> = {
  queued: { label: "Waiting", tone: "gray" },
  running: { label: "Scanning", tone: "blue" },
  completed: { label: "Done", tone: "green" },
  failed: { label: "Failed", tone: "red" },
  cancelled: { label: "Cancelled", tone: "gray" },
};

export function ScanPill({ status }: { status: ScanStatus }) {
  return <Pill tone={SCAN[status].tone}>{SCAN[status].label}</Pill>;
}

export const FIX_LABEL: Record<FixStatus, string> = {
  proposed: "Needs review",
  approved: "Approved",
  applied: "Checking",
  verified: "Verified",
  rolled_back: "Undone",
  failed: "Failed",
};

const FIX_TONE: Record<FixStatus, Tone> = {
  proposed: "orange",
  approved: "blue",
  applied: "blue",
  verified: "green",
  rolled_back: "gray",
  failed: "red",
};

export function FixPill({ status, manual = false }: { status: FixStatus; manual?: boolean }) {
  if (manual) return <Pill tone="purple">Fix by hand</Pill>;
  return <Pill tone={FIX_TONE[status]}>{FIX_LABEL[status]}</Pill>;
}

export function PageTitle({
  title,
  description,
  children,
}: {
  title: string;
  description?: React.ReactNode;
  children?: React.ReactNode;
}) {
  return (
    <div className="mb-5 flex flex-wrap items-end justify-between gap-x-6 gap-y-4">
      <div className="min-w-0 max-w-full">
        <h1
          title={title.length > 40 ? title : undefined}
          className={cn(
            "font-light tracking-[-0.03em] [overflow-wrap:anywhere]",
            title.length > 40 ? "line-clamp-3 text-2xl leading-tight sm:text-3xl sm:leading-tight" : "text-[32px] leading-tight sm:text-[40px]",
          )}
        >
          {title}
        </h1>
        {description ? (
          <p className="mt-1 text-sm text-muted [overflow-wrap:anywhere]">{description}</p>
        ) : null}
      </div>
      {children ? <div className="flex flex-wrap gap-2">{children}</div> : null}
    </div>
  );
}

export function CardHeading({
  title,
  note,
  children,
}: {
  title: string;
  note?: React.ReactNode;
  children?: React.ReactNode;
}) {
  return (
    <div className="flex items-start justify-between gap-3">
      <div className="min-w-0">
        <h2 className="text-lg font-medium tracking-tight">{title}</h2>
        {note ? <p className="mt-0.5 text-[13px] text-muted">{note}</p> : null}
      </div>
      {children}
    </div>
  );
}

export function Empty({
  icon: Icon,
  title,
  children,
  action,
}: {
  icon: LucideIcon;
  title: string;
  children?: React.ReactNode;
  action?: React.ReactNode;
}) {
  return (
    <div className="flex flex-col items-center px-6 py-14 text-center">
      <span className="grid h-12 w-12 place-items-center rounded-full bg-white shadow-pill">
        <Icon className="h-5 w-5" aria-hidden />
      </span>
      <p className="mt-4 text-base font-medium">{title}</p>
      {children ? <p className="mt-1.5 max-w-md leading-6 text-muted">{children}</p> : null}
      {action ? <div className="mt-5">{action}</div> : null}
    </div>
  );
}

export function Notice({
  tone = "red",
  children,
}: {
  tone?: "red" | "green" | "amber";
  children: React.ReactNode;
}) {
  const style = {
    red: "bg-red-100 text-red-900",
    green: "bg-emerald-100 text-emerald-900",
    amber: "bg-amber-100 text-amber-900",
  }[tone];
  return (
    <p
      role={tone === "red" ? "alert" : "status"}
      className={cn("rounded-2xl px-4 py-3 text-sm leading-5", style)}
    >
      {children}
    </p>
  );
}

/** Tells people what is copied when the operator keeps the list of accounts in a Google Sheet. */
export function SheetNotice() {
  return (
    <p className="text-xs leading-5 text-muted">
      The people who run this service keep a list of accounts in a private Google Sheet: name,
      email, sign-up and last sign-in dates, the number of projects and scans, and whether GitHub
      is connected. Your code, findings and password are never in it. Deleting your account
      removes your row.
    </p>
  );
}

export function Unavailable({ message }: { message: string }) {
  return (
    <div className="card p-6">
      <Notice>{message}</Notice>
    </div>
  );
}
