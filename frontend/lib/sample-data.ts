import type { Finding, Repository } from '@/types';

// Placeholder content until the API exposes endpoints for listing projects and findings.
export const REPOSITORIES: Repository[] = [
  { id: 'payments', name: 'payments-api', lastScan: '2 hours ago', finish: 'ember' },
  { id: 'storefront', name: 'storefront-web', lastScan: 'yesterday', finish: 'cobalt' },
  { id: 'identity', name: 'identity-service', lastScan: '3 days ago', finish: 'pine' },
  { id: 'agents', name: 'agent-skills', lastScan: '5 days ago', finish: 'plum' },
];

export const FINDINGS: Finding[] = [
  { id: '1', repositoryId: 'payments', title: 'Hardcoded AWS access key', severity: 'Critical', file: 'src/config/aws.ts', line: 12, description: 'An access key is written in plain text. Revoke it in AWS, then load the new one from the environment.', status: 'Open' },
  { id: '2', repositoryId: 'payments', title: 'Database URL contains a password', severity: 'Critical', file: 'deploy/settings.py', line: 31, description: 'The connection string includes the database password. Change the password and move the URL to a secret store.', status: 'Open' },
  { id: '3', repositoryId: 'payments', title: 'SQL built from user input', severity: 'High', file: 'app/api/user.py', line: 45, description: 'A request value is joined into a query. Pass it as a bound parameter instead.', status: 'Open' },
  { id: '4', repositoryId: 'storefront', title: 'Environment file committed', severity: 'Critical', file: '.env', line: 1, description: 'The .env file is tracked by git. Remove it, add it to .gitignore and rotate the values it held.', status: 'Open' },
  { id: '5', repositoryId: 'storefront', title: 'Outdated lodash version', severity: 'Medium', file: 'package.json', line: 10, description: 'The installed version has a known prototype pollution issue. Upgrade to the latest release.', status: 'Fixed' },
  { id: '6', repositoryId: 'storefront', title: 'High entropy string in source', severity: 'High', file: 'lib/analytics.ts', line: 8, description: 'This value looks like a token. Check whether it is a secret, and rotate it if so.', status: 'Open' },
  { id: '7', repositoryId: 'identity', title: 'Missing CSRF protection', severity: 'High', file: 'app/auth.py', line: 102, description: 'The sign-in form accepts posts without a CSRF token.', status: 'Ignored' },
  { id: '8', repositoryId: 'identity', title: 'JWT stored in a test fixture', severity: 'Medium', file: 'tests/fixtures/session.json', line: 4, description: 'A signed token is saved in the fixture. Replace it with one generated during the test.', status: 'Open' },
  { id: '9', repositoryId: 'agents', title: 'Skill requests full disk access', severity: 'Medium', file: 'skills/cleanup/SKILL.md', line: 6, description: 'The skill only edits one folder. Limit its permission to that folder.', status: 'Open' },
];

export const openFindings = (findings: Finding[]) => findings.filter((f) => f.status === 'Open');
