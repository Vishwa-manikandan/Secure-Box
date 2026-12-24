"use client";
import type { ReactNode } from 'react';
import type { Overview } from '@/lib/api';
import { AddRepository } from './AddRepository';
import { Notice } from './Notice';
import { Button } from './ui/Button';
import { Wallet } from './wallet/Wallet';

interface OverviewPageProps {
  title: string;
  overview: Overview | null;
  error: string | null;
  refresh: () => void;
  onAdded?: (id: number) => void;
  /** The wallet and the list beside it, once there is something to show. */
  children: ReactNode;
}

export const OverviewPage = ({ title, overview, error, refresh, onAdded, children }: OverviewPageProps) => {
  const empty = overview?.repositories.length === 0;

  return (
    <>
      <header className="flex flex-wrap items-center justify-between gap-3 mb-6 lg:mb-8">
        <h1 className="text-3xl font-semibold tracking-tight">{title}</h1>
        {overview && (
          <AddRepository
            onAdded={(id) => {
              refresh();
              onAdded?.(id);
            }}
          />
        )}
      </header>
      {error && (
        <div className="mb-6" role="alert">
          <Notice title="No connection to the backend">
            <p>{error}</p>
            <Button quiet onClick={refresh}>Try again</Button>
          </Notice>
        </div>
      )}
      {!overview && !error && <p className="text-muted-foreground">Loading repositories</p>}
      {overview && (
        <div className="grid gap-8 xl:grid-cols-[minmax(0,420px)_minmax(0,1fr)] xl:gap-10 items-start">
          {empty ? (
            <>
              <Wallet cards={[]} value={0} label="Open findings" selectedId={null} onSelect={() => {}} />
              <Notice title="Your wallet is empty">
                <p>Add a repository to scan it for exposed keys, tokens and passwords. It appears here as a card.</p>
              </Notice>
            </>
          ) : children}
        </div>
      )}
    </>
  );
};
