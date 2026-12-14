/**
 * SAMPLE DATA ONLY.
 *
 * None of this is produced by the scanner. Every surface that renders these
 * values must show a visible "Sample" label so it cannot be mistaken for a
 * real scan result, repository connection or workflow run.
 */

export interface DemoProject {
  id: string;
  name: string;
  description: string;
  initials: string;
}

export const DEMO_PROJECTS: [DemoProject, ...DemoProject[]] = [
  {
    id: "securebox-core",
    name: "Securebox Core",
    description: "Local workspace",
    initials: "SB",
  },
  {
    id: "payments-platform",
    name: "Payments Platform",
    description: "Sample project",
    initials: "PP",
  },
  {
    id: "edge-gateway",
    name: "Edge Gateway",
    description: "Sample project",
    initials: "EG",
  },
];

export interface DemoRepository {
  id: string;
  name: string;
  description: string;
  branch: string;
  language: string;
  lastScan: string;
  findings: number;
  critical: number;
}

export const DEMO_REPOSITORIES: DemoRepository[] = [
  {
    id: "payments-api",
    name: "acme/payments-api",
    description: "Card authorization and settlement service",
    branch: "main",
    language: "TypeScript",
    lastScan: "18 minutes ago",
    findings: 7,
    critical: 1,
  },
  {
    id: "edge-gateway",
    name: "acme/edge-gateway",
    description: "Public API gateway and rate limiting",
    branch: "release/2026.10",
    language: "Go",
    lastScan: "2 hours ago",
    findings: 3,
    critical: 0,
  },
  {
    id: "mobile-bff",
    name: "acme/mobile-bff",
    description: "Backend-for-frontend for the mobile app",
    branch: "main",
    language: "Python",
    lastScan: "Yesterday",
    findings: 12,
    critical: 2,
  },
];

export interface DemoNotification {
  id: string;
  title: string;
  description: string;
  time: string;
  unread: boolean;
}

export const DEMO_NOTIFICATIONS: DemoNotification[] = [
  {
    id: "n1",
    title: "Sample scan completed",
    description: "27 files analyzed · 3 findings",
    time: "12m",
    unread: true,
  },
  {
    id: "n2",
    title: "Sample high-severity finding",
    description: "Hardcoded credential in config/settings.py",
    time: "1h",
    unread: true,
  },
  {
    id: "n3",
    title: "Sample SARIF export ready",
    description: "payments-api · main",
    time: "3h",
    unread: false,
  },
];

export const DEMO_WORKFLOW = {
  name: "Nightly repository scan",
  description: "Discover, analyze and export SARIF for the default branch.",
  stage: "Analyze",
  progress: 68,
  detail: "847 of 1,240 files analyzed · sample run",
  steps: [
    { label: "Discover", state: "complete" as const },
    { label: "Analyze", state: "active" as const },
    { label: "Findings", state: "pending" as const },
    { label: "SARIF", state: "pending" as const },
  ],
};

export interface SampleDiffLine {
  type: "context" | "add" | "remove";
  oldLine: number | null;
  newLine: number | null;
  content: string;
}

export const SAMPLE_DIFF = {
  file: "src/server/session.ts",
  additions: 5,
  deletions: 3,
  lines: [
    { type: "context", oldLine: 12, newLine: 12, content: "export function createSession() {" },
    { type: "remove", oldLine: 13, newLine: null, content: "  const secret = \"sb_live_9f2c...\";" },
    { type: "add", oldLine: null, newLine: 13, content: "  const secret = process.env.SESSION_SECRET;" },
    { type: "add", oldLine: null, newLine: 14, content: "  if (!secret) throw new Error(\"SESSION_SECRET is required\");" },
    { type: "context", oldLine: 14, newLine: 15, content: "  return sign({ sub: user.id }, secret, {" },
    { type: "context", oldLine: 15, newLine: 16, content: "    expiresIn: \"15m\"," },
    { type: "context", oldLine: 16, newLine: 17, content: "  });" },
    { type: "context", oldLine: 17, newLine: 18, content: "}" },
  ] as SampleDiffLine[],
};
