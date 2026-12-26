import type { ReactNode } from 'react';

export const Notice = ({ title, children }: { title: string; children: ReactNode }) => (
  <section className="rounded-[20px] bg-card border border-border p-6">
    <h2 className="text-xl font-semibold tracking-tight mb-2">{title}</h2>
    <div className="text-muted-foreground max-w-[60ch] space-y-4">{children}</div>
  </section>
);
