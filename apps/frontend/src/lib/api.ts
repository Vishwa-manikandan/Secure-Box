/** Types shared by server and browser code. They mirror the API schemas. */

export type Severity = "critical" | "high" | "medium" | "low" | "info";
export const SEVERITIES: Severity[] = ["critical", "high", "medium", "low", "info"];
export type SeverityCounts = Partial<Record<Severity, number>>;

export interface User {
  id: number;
  email: string | null;
  display_name: string | null;
  created_at: string;
  email_verified_at: string | null;
}

export interface AuthOptions {
  registration_enabled: boolean;
  password_min_length: number;
  github_enabled: boolean;
  private_repositories: boolean;
  local_scan_enabled: boolean;
  max_upload_bytes: number;
  email_enabled: boolean;
  package_check_enabled: boolean;
  accounts_in_google_sheet: boolean;
}

export interface GitHubConnection {
  connected: boolean;
  login: string | null;
  available: boolean;
}

export interface Finding {
  rule_id: string;
  title: string;
  severity: Severity;
  category: string;
  path: string;
  line: number;
  column: number;
  snippet: string;
  fingerprint: string;
  confidence: number;
  cwe: string | null;
  remediation: string;
  /** Set for a package with known vulnerabilities. */
  details: {
    package: string;
    ecosystem: string;
    version: string;
    fixed_version: string | null;
    advisories: { id: string; name: string; summary: string; severity: Severity }[];
  } | null;
  dismissed: boolean;
}

/** A stored finding, as listed page by page. */
export interface FindingRow extends Finding {
  id: number;
}
export const FINDINGS_PAGE = 50;

export interface Coverage {
  files_discovered: number;
  files_scanned: number;
  files_skipped: number;
  bytes_scanned: number;
  skipped: { path: string; reason: string; size: number | null }[];
  skipped_counts: Record<string, number>;
  ignored_directories: string[];
  truncated: boolean;
  notes: string[];
}

export type ScanStatus = "queued" | "running" | "completed" | "failed" | "cancelled";

export interface ScanSummary {
  id: string;
  project_id: number | null;
  label: string | null;
  target: string;
  target_name: string;
  status: ScanStatus;
  commit_sha: string | null;
  branch: string | null;
  created_at: string;
  completed_at: string | null;
  error: string | null;
  duration_ms: number;
  files_discovered: number;
  files_scanned: number;
  files_skipped: number;
  findings_count: number;
  dismissed_count: number;
  severity_counts: SeverityCounts;
  score: number | null;
}

export interface ScanReport extends ScanSummary {
  coverage: Coverage;
}

export interface Page<T> {
  items: T[];
  total: number;
}

export interface ComparisonFinding {
  rule_id: string;
  title: string;
  severity: Severity;
  path: string;
  line: number;
}

export interface ScanComparison {
  base: { scan_id: string; created_at: string | null };
  counts: { new: number; fixed: number; reopened: number; unchanged: number };
  new: ComparisonFinding[];
  fixed: ComparisonFinding[];
  reopened: ComparisonFinding[];
}

export interface Project {
  id: number;
  name: string;
  source_type: "github" | "upload" | "local";
  repository_name: string | null;
  default_branch: string | null;
  last_commit_sha: string | null;
  last_synced_at: string | null;
  last_sync_error: string | null;
  created_at: string;
}

export interface Rule {
  id: string;
  title: string;
  severity: Severity;
  category: string;
  description: string;
  remediation: string;
  cwe: string | null;
  fileGlobs: string[];
}

export type FixStatus =
  | "proposed"
  | "approved"
  | "applied"
  | "verified"
  | "rolled_back"
  | "failed";

export interface Fix {
  id: string;
  scan_id: string;
  title: string;
  severity: Severity;
  project_name: string;
  fingerprint: string;
  rule_id: string;
  path: string;
  status: FixStatus;
  explanation: string;
  impact: string;
  patch: string | null;
  manual_steps: string[];
  generated_by: string;
  verification: {
    passed?: boolean;
    remainingFindings?: string[];
    testsRun?: boolean;
    testExitCode?: number | null;
  };
  error: string | null;
  created_at: string;
  verified_at: string | null;
}

export interface OverviewProject {
  id: number;
  number: number;
  name: string;
  source_type: string;
  score: number | null;
  findings_count: number | null;
  severity_counts: SeverityCounts;
  last_scan_id: string | null;
  last_scan_at: string | null;
}

export interface Overview {
  score: number | null;
  score_change: number | null;
  open_findings: SeverityCounts;
  open_total: number;
  projects_total: number;
  /** The projects changed last. */
  projects: OverviewProject[];
  pending_fixes: Fix[];
  pending_fixes_total: number;
  priorities: {
    scan_id: string;
    fingerprint: string;
    title: string;
    severity: Severity;
    path: string;
    line: number;
    project_name: string;
    fix_id: string | null;
    fix_status: FixStatus | null;
  }[];
  activity: {
    id: string;
    label: string;
    status: ScanStatus;
    created_at: string;
    findings_count: number;
  }[];
  activity_slots: { start: string; scans: number; failed: number }[];
  latest_scan: ScanSummary | null;
}

export function isActive(status: ScanStatus): boolean {
  return status === "queued" || status === "running";
}

export function plural(count: number, one: string, many = `${one}s`): string {
  return `${count.toLocaleString("en")} ${count === 1 ? one : many}`;
}

export function formatDuration(ms: number): string {
  if (ms < 1000) return `${ms} ms`;
  if (ms < 60_000) return `${(ms / 1000).toFixed(1)} s`;
  return `${Math.floor(ms / 60_000)} min ${Math.round((ms % 60_000) / 1000)} s`;
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 ** 2) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / 1024 ** 2).toFixed(1)} MB`;
}

/** Only allow redirects to paths of this app. */
export function safeNext(value: string | null | undefined): string {
  if (!value || !value.startsWith("/") || /^\/[/\\]/.test(value)) return "/";
  if (/^\/(login|register|session|forgot|reset|verify)\b/.test(value)) return "/";
  return value;
}
