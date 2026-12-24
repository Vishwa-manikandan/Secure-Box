"use client";
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import {
  Code2, Cpu, FolderGit2, GitMerge, History, LayoutDashboard, Library, Settings, ShieldAlert, Wrench,
} from 'lucide-react';
import { cn } from '@/lib/utils';

const NAVIGATION = [
  { name: 'Dashboard', href: '/', icon: LayoutDashboard },
  { name: 'Security Center', href: '/security', icon: ShieldAlert },
];

// Give an entry an href and move it up once its page exists.
const PLANNED = [
  { name: 'Repositories', icon: FolderGit2 },
  { name: 'Code Review', icon: Code2 },
  { name: 'Auto Repair', icon: Wrench },
  { name: 'Skill Studio', icon: Cpu },
  { name: 'Skill Library', icon: Library },
  { name: 'Workflows', icon: GitMerge },
  { name: 'Scan History', icon: History },
  { name: 'Settings', icon: Settings },
];

/** A closed pocket: the wallet reduced to its silhouette. */
const Mark = () => (
  <svg viewBox="0 0 32 32" className="w-8 h-8" aria-hidden="true">
    <rect x="2" y="3" width="28" height="20" rx="6" fill="#ec5a1d" />
    <rect x="2" y="7" width="28" height="20" rx="6" fill="#231fd8" />
    <path d="M2 17 Q2 12 7 12 H9 C12 12 12 16 16 16 C20 16 20 12 23 12 H25 Q30 12 30 17 V24 Q30 29 25 29 H7 Q2 29 2 24 Z" fill="#0b0c14" />
  </svg>
);

export const Sidebar = () => {
  const pathname = usePathname();

  return (
    <aside className="lg:fixed lg:inset-y-0 lg:left-0 lg:w-60 flex items-center lg:items-stretch lg:flex-col justify-between lg:justify-start gap-3 lg:gap-8 px-4 pt-4 lg:py-8 lg:overflow-y-auto">
      <Link href="/" className="flex items-center gap-2.5 lg:px-3 rounded-lg">
        <Mark />
        <span className="font-semibold tracking-tight text-xl max-[400px]:sr-only">Securebox</span>
      </Link>

      <nav aria-label="Main" className="flex lg:flex-col gap-1">
        {NAVIGATION.map((item) => {
          const active = pathname === item.href;
          return (
            <Link
              key={item.name}
              href={item.href}
              aria-current={active ? 'page' : undefined}
              className={cn(
                'flex items-center gap-3 px-3 h-10 rounded-xl text-sm lg:text-[15px] font-medium whitespace-nowrap',
                active ? 'bg-card' : 'text-muted-foreground hover:text-foreground',
              )}
            >
              <item.icon className="w-[18px] h-[18px] hidden lg:block" />
              {item.name}
            </Link>
          );
        })}
      </nav>

      <div className="hidden lg:block">
        <p className="px-3 mb-1 text-sm text-muted-foreground">Coming later</p>
        <ul>
          {PLANNED.map((item) => (
            <li key={item.name} className="flex items-center gap-3 px-3 h-9 text-[15px] text-muted-foreground">
              <item.icon className="w-[18px] h-[18px]" />
              {item.name}
            </li>
          ))}
        </ul>
      </div>
    </aside>
  );
};
