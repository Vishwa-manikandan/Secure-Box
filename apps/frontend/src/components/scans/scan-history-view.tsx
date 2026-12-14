"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import { ArrowUpRight, History } from "lucide-react";

import { DataTable, type DataTableColumn } from "@/components/data/data-table";
import { FilterBar } from "@/components/data/filter-bar";
import { SeverityCounts } from "@/components/security/severity-counts";
import { StatusBadge } from "@/components/status-badge";
import { buttonVariants } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { formatDate, formatDuration, type ScanSummary } from "@/lib/api";
import { percent } from "@/lib/format";

const STATUS_OPTIONS = [
  { value: "all", label: "All statuses" },
  { value: "queued", label: "Queued" },
  { value: "running", label: "Running" },
  { value: "completed", label: "Completed" },
  { value: "failed", label: "Failed" },
  { value: "cancelled", label: "Cancelled" },
];

const SEVERITY_OPTIONS = [
  { value: "all", label: "Any severity" },
  { value: "critical", label: "Has critical" },
  { value: "high", label: "Has high" },
  { value: "medium", label: "Has medium" },
  { value: "low", label: "Has low" },
];

export function ScanHistoryView({ scans }: { scans: ScanSummary[] }) {
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("all");
  const [severity, setSeverity] = useState("all");

  const filtered = useMemo(() => {
    const normalized = query.trim().toLowerCase();
    return scans.filter((scan) => {
      const matchesQuery =
        !normalized ||
        `${scan.label ?? ""} ${scan.target} ${scan.target_name}`
          .toLowerCase()
          .includes(normalized);
      const matchesStatus = status === "all" || scan.status === status;
      const matchesSeverity =
        severity === "all" || (scan.severity_counts[severity] ?? 0) > 0;
      return matchesQuery && matchesStatus && matchesSeverity;
    });
  }, [query, scans, severity, status]);

  const columns: DataTableColumn<ScanSummary>[] = [
    {
      id: "scan",
      header: "Scan",
      cell: (scan) => (
        <div className="min-w-0">
          <Link
            href={`/scans/${scan.id}`}
            className="block max-w-[240px] truncate text-[12.5px] font-medium text-foreground no-underline transition-colors hover:text-primary"
          >
            {scan.label ?? scan.target_name}
          </Link>
          <span className="mt-0.5 block font-mono text-[10px] text-muted-foreground">
            {formatDate(scan.created_at)}
          </span>
        </div>
      ),
    },
    {
      id: "target",
      header: "Target",
      cell: (scan) => (
        <span className="block max-w-[220px] truncate font-mono text-[10.5px] text-muted-foreground">
          {scan.target}
        </span>
      ),
      headerClassName: "hidden md:table-cell",
      className: "hidden md:table-cell",
    },
    {
      id: "status",
      header: "Status",
      cell: (scan) => <StatusBadge status={scan.status} />,
    },
    {
      id: "findings",
      header: "Findings",
      align: "right",
      cell: (scan) => (
        <div className="flex flex-col items-end gap-1">
          <span className="font-mono text-[12px] tabular-nums text-foreground">
            {scan.findings_count}
          </span>
          <SeverityCounts counts={scan.severity_counts} />
        </div>
      ),
    },
    {
      id: "coverage",
      header: "Coverage",
      align: "right",
      cell: (scan) => {
        const value = percent(scan.files_scanned, scan.files_discovered);
        return (
          <div className="flex items-center justify-end gap-2">
            <span className="font-mono text-[10px] tabular-nums text-muted-foreground">
              {scan.files_scanned}/{scan.files_discovered}
            </span>
            <span
              className="h-1 w-10 overflow-hidden rounded-full bg-white/[0.07]"
              role="img"
              aria-label={`${value}% of discovered files analyzed`}
            >
              <span
                className="block h-full rounded-full bg-primary"
                style={{ width: `${value}%` }}
              />
            </span>
          </div>
        );
      },
      headerClassName: "hidden sm:table-cell",
      className: "hidden sm:table-cell",
    },
    {
      id: "duration",
      header: "Run",
      align: "right",
      cell: (scan) => (
        <span className="font-mono text-[10.5px] tabular-nums text-muted-foreground">
          {formatDuration(scan.duration_ms)}
        </span>
      ),
      headerClassName: "hidden lg:table-cell",
      className: "hidden lg:table-cell",
    },
    {
      id: "open",
      header: "",
      align: "right",
      cell: (scan) => (
        <Link
          href={`/scans/${scan.id}`}
          aria-label={`Open scan ${scan.label ?? scan.target_name}`}
          className="inline-flex text-muted-foreground transition-colors hover:text-foreground"
        >
          <ArrowUpRight className="h-3.5 w-3.5" aria-hidden />
        </Link>
      ),
      headerClassName: "w-10",
    },
  ];

  return (
    <div className="space-y-3">
      <FilterBar
        searchValue={query}
        onSearchChange={setQuery}
        searchPlaceholder="Filter by label or target…"
        filters={[
          { id: "status", label: "Status", value: status, options: STATUS_OPTIONS, onChange: setStatus },
          {
            id: "severity",
            label: "Severity",
            value: severity,
            options: SEVERITY_OPTIONS,
            onChange: setSeverity,
          },
        ]}
        resultLabel={`${filtered.length} of ${scans.length} scans`}
        onClear={() => {
          setQuery("");
          setStatus("all");
          setSeverity("all");
        }}
        showClear={query.length > 0 || status !== "all" || severity !== "all"}
      />

      <DataTable
        columns={columns}
        rows={filtered}
        getRowKey={(scan) => scan.id}
        caption="Stored repository scans"
        empty={
          <div className="rounded-lg border border-border bg-surface">
            <EmptyState
              compact
              icon={History}
              title={scans.length === 0 ? "No scans yet" : "No scans match"}
              description={
                scans.length === 0
                  ? "Run the first scan to see findings, coverage and SARIF exports here."
                  : "Adjust the filters to see the rest of your scan history."
              }
              action={
                scans.length === 0 ? (                  <Link href="/scans?new=1" className={buttonVariants({ variant: "outline" })}>
                    Run the first scan
                  </Link>
                ) : null
              }
            />
          </div>
        }
        footer={
          scans.length > 0
            ? `${filtered.length} shown · ${scans.length} most recent scans loaded`
            : undefined
        }
      />
    </div>
  );
}
