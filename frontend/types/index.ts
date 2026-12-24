export type Severity = 'Low' | 'Medium' | 'High' | 'Critical';

/** Colour treatment of a card in the wallet. */
export type CardFinish = 'ember' | 'cobalt' | 'pine' | 'plum';

export interface SecurityMetric {
  label: string;
  value: string | number;
  trend: 'up' | 'down' | 'stable';
  severity?: Severity;
}

export interface Finding {
  id: number;
  repositoryId: number;
  repository: string;
  title: string;
  severity: Severity;
  file: string;
  line: number;
  description: string;
  /** The secret, masked by the API. */
  evidence: string | null;
  status: 'Open' | 'Fixed' | 'Ignored';
}

export interface Scan {
  status: 'pending' | 'running' | 'completed' | 'failed' | 'cancelled';
  /** ISO time the scan ended, if it has. */
  completedAt: string | null;
  summary: string | null;
}

export interface Repository {
  id: number;
  name: string;
  finish: CardFinish;
  lastScan: Scan | null;
  /** Whether any scan has completed, so that a count of findings means something. */
  scanned: boolean;
}
