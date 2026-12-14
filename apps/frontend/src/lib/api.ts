export type Severity = "critical" | "high" | "medium" | "low" | "info";

export interface Finding {
  rule_id: string;
  title: string;
  severity: Severity;
  category: string;
  path: string;
  line: number;
  column: number;
  end_line?: number | null;
  end_column?: number | null;
  snippet: string;
  fingerprint: string;
  confidence: number;
  cwe: string | null;
  remediation: string;
}

export interface InventoryEntry {
  path: string;
  size: number;
  language: string;
}

export interface SkipEntry {
  path: string;
  reason: string;
  size?: number;
}

export interface Coverage {
  files_discovered: number;
  files_scanned: number;
  files_skipped: number;
  bytes_scanned: number;
  skipped: SkipEntry[];
  skipped_counts: Record<string, number>;
  ignored_directories: string[];
  inventory?: InventoryEntry[];
  files_by_language?: Record<string, number>;
  inventory_truncated?: boolean;
  truncated: boolean;
  notes: string[];
}

export interface ScanSummary {
  id: string;
  label: string | null;
  target: string;
  target_name: string;
  status: string;
  created_at: string;
  queued_at?: string | null;
  started_at?: string | null;
  commit_sha?: string | null;
  branch?: string | null;
  cancel_requested_at?: string | null;
  cancelled_at?: string | null;
  completed_at: string | null;
  error?: string | null;
  error_code?: string | null;
  duration_ms: number;
  files_discovered: number;
  files_scanned: number;
  files_skipped: number;
  findings_count: number;
  severity_counts: Record<string, number>;
}

export interface ScanDetail extends ScanSummary {
  findings: Finding[];
  coverage: Coverage;
}

export interface ScanHistory {
  items: ScanSummary[];
  total: number;
  limit: number;
  offset: number;
}

export interface ComparisonCounts {
  new: number;
  fixed: number;
  reopened: number;
  unchanged: number;
  net_change: number;
}

export interface ComparisonFinding {
  rule_id: string;
  title: string;
  severity: Severity;
  path: string;
  line: number;
  snippet: string;
  previously_seen_in?: string;
}

export interface ScanComparison {
  base: { scan_id: string; label: string | null; created_at: string | null };
  head: { scan_id: string; label: string | null; created_at: string | null };
  counts: ComparisonCounts;
  new: ComparisonFinding[];
  fixed: ComparisonFinding[];
  reopened: ComparisonFinding[];
  unchanged: ComparisonFinding[];
  truncated: boolean;
}

export interface Project {
  id: number;
  name: string;
  source_type: string;
  repository_path: string;
  repository_name: string | null;
  default_branch: string | null;
  external_id: string | null;
  last_commit_sha: string | null;
  last_synced_at: string | null;
  last_sync_error: string | null;
  created_at: string;
  updated_at: string;
}

export interface ProjectList {
  items: Project[];
  total: number;
}

export interface RepositorySnapshot {
  owner: string;
  name: string;
  full_name: string;
  ref: string;
  commit_sha: string;
  files: number;
  bytes: number;
}

export interface ProjectImportResult {
  project: Project;
  repository: RepositorySnapshot;
  scan: ScanSummary | null;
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
  confidence?: number;
}

export interface RuleCatalog {
  total: number;
  rules: Rule[];
}

const API_BASE = process.env.SECUREBOX_API_URL ?? "http://127.0.0.1:8000";

type ApiResult<T> =
  | { data: T; error: null; status: number }
  | { data: null; error: string; status: number };

export async function fetchApi<T>(path: string): Promise<ApiResult<T>> {
  try {
    const response = await fetch(`${API_BASE}/api/v1${path}`, {
      cache: "no-store",
      headers: { Accept: "application/json" },
    });
    if (!response.ok) {
      return {
        data: null,
        error: `Backend responded with HTTP ${response.status}.`,
        status: response.status,
      };
    }
    return { data: (await response.json()) as T, error: null, status: response.status };
  } catch {
    return {
      data: null,
      error: `Cannot reach the Securebox API at ${API_BASE}. Is the backend running?`,
      status: 0,
    };
  }
}

export function formatDate(value: string | null): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat("en", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
}

export function formatDuration(ms: number): string {
  if (ms < 1000) return `${ms} ms`;
  return `${(ms / 1000).toFixed(1)} s`;
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}
