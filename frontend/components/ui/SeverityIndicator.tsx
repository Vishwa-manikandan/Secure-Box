import type { Severity } from '@/types';
import { cn } from '@/lib/utils';

const STYLES: Record<Severity, string> = {
  Critical: 'bg-[#c5300f] text-white',
  High: 'bg-[#ffd9a8] text-[#6b2b00]',
  Medium: 'bg-[#fff0b8] text-[#5a4300]',
  Low: 'bg-[#d9e6ff] text-[#0b2f98]',
};

export const SeverityIndicator = ({ severity, className }: { severity: Severity; className?: string }) => (
  <span className={cn('inline-block min-w-18 text-center px-2.5 py-0.5 rounded-full text-[13px] font-medium', STYLES[severity], className)}>
    {severity}
  </span>
);
