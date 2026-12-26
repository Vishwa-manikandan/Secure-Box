import type { CardFinish, Finding, Repository, Scan, Severity } from '@/types';

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000/api/v1';

interface ApiProject { id: number; name: string }
interface ApiScan { id: number; project_id: number; status: Scan['status']; completed_at: string | null; summary: string | null }
interface ApiFinding {
  id: number; project_id: number; severity: string; file_path: string; line_number: number;
  description: string; remediation: string | null; evidence_reference: string | null; status: string;
}

export interface Overview {
  repositories: Repository[];
  findings: Finding[];
}

const FINISHES: CardFinish[] = ['ember', 'cobalt', 'pine', 'plum'];

const capitalize = (value: string) => value.charAt(0).toUpperCase() + value.slice(1).toLowerCase();

async function request<T>(path: string, body?: unknown): Promise<T> {
  let response: Response;
  try {
    response = await fetch(API_URL + path, {
      cache: 'no-store',
      ...(body !== undefined && {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      }),
    });
  } catch {
    throw new Error(`Can’t reach the Securebox API at ${API_URL}. Start the backend, then try again.`);
  }
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = data?.detail;
    const message = Array.isArray(detail) ? detail[0]?.msg?.replace(/^Value error, /, '') : detail;
    throw new Error(message ?? `The API answered with an error (${response.status}).`);
  }
  return data as T;
}

export async function fetchOverview(): Promise<Overview> {
  const [projects, scans, findings] = await Promise.all([
    request<ApiProject[]>('/projects/'),
    request<ApiScan[]>('/scans/'),
    request<ApiFinding[]>('/findings/'),
  ]);

  const repositories = projects.map((project, i): Repository => {
    const own = scans.filter((s) => s.project_id === project.id); // Newest first.
    return {
      id: project.id,
      name: project.name,
      finish: FINISHES[i % FINISHES.length],
      lastScan: own[0] ? { status: own[0].status, completedAt: own[0].completed_at, summary: own[0].summary } : null,
      scanned: own.some((s) => s.status === 'completed'),
    };
  });

  return {
    repositories,
    findings: findings.map((f): Finding => ({
      id: f.id,
      repositoryId: f.project_id,
      repository: repositories.find((r) => r.id === f.project_id)?.name ?? '',
      title: f.description,
      severity: capitalize(f.severity) as Severity,
      file: f.file_path,
      line: f.line_number,
      description: f.remediation ?? '',
      evidence: f.evidence_reference,
      status: capitalize(f.status) as Finding['status'],
    })),
  };
}

export const startScan = (repositoryId: number) => request<unknown>('/scans/', { project_id: repositoryId });

export type Source = 'github' | 'local';

export const addRepository = (source: Source, path: string) =>
  request<ApiProject>('/projects/', { source_type: source, repository_path: path });

/** Names to suggest. Empty when the backend has no GitHub token. */
export const fetchGitHubRepositories = () => request<string[]>('/github/repos');

export const openFindings = (findings: Finding[]) => findings.filter((f) => f.status === 'Open');

export const isScanning = (repository: Repository) => repository.lastScan?.status === 'running';

export function describeScan({ lastScan }: Repository): string {
  if (!lastScan) return 'Not scanned yet';
  if (lastScan.status === 'running') return 'Scanning now';
  if (lastScan.status === 'failed') return 'Last scan failed';
  return `Scanned ${timeAgo(lastScan.completedAt)}`;
}

function timeAgo(iso: string | null): string {
  if (!iso) return '';
  const minutes = Math.round((Date.now() - new Date(iso).getTime()) / 60_000);
  if (minutes < 1) return 'just now';
  const format = new Intl.RelativeTimeFormat('en', { numeric: 'auto' });
  if (minutes < 60) return format.format(-minutes, 'minute');
  if (minutes < 60 * 24) return format.format(-Math.round(minutes / 60), 'hour');
  return format.format(-Math.round(minutes / 60 / 24), 'day');
}
