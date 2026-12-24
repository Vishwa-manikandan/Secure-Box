import type { ComponentProps } from 'react';
import { cn } from '@/lib/utils';

export const Button = ({ quiet, className, ...props }: ComponentProps<'button'> & { quiet?: boolean }) => (
  <button
    type="button"
    className={cn(
      'h-10 px-4 rounded-full text-sm font-medium whitespace-nowrap disabled:opacity-60 disabled:cursor-default',
      quiet ? 'bg-card border border-border enabled:hover:bg-muted' : 'bg-primary text-primary-foreground enabled:hover:bg-[#1612ad]',
      className,
    )}
    {...props}
  />
);
