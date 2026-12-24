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
  id: string;
  repositoryId: string;
  title: string;
  severity: Severity;
  file: string;
  line: number;
  description: string;
  status: 'Open' | 'Fixed' | 'Ignored';
}

export interface Repository {
  id: string;
  name: string;
  lastScan: string;
  finish: CardFinish;
}
