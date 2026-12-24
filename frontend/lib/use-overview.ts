"use client";
import { useCallback, useEffect, useState } from 'react';
import { fetchOverview, isScanning, type Overview } from './api';

const POLL_MS = 1500;

/** Everything the wallet shows. Refreshes by itself while a scan is running. */
export function useOverview() {
  const [overview, setOverview] = useState<Overview | null>(null);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(
    () =>
      fetchOverview().then(
        (next) => {
          setOverview(next);
          setError(null);
        },
        (e: Error) => setError(e.message),
      ),
    [],
  );

  useEffect(() => {
    void refresh();
  }, [refresh]);

  // Each refresh replaces overview, which schedules the next one until no scan is left running.
  useEffect(() => {
    if (error || !overview?.repositories.some(isScanning)) return;
    const timer = setTimeout(refresh, POLL_MS);
    return () => clearTimeout(timer);
  }, [overview, error, refresh]);

  return { overview, error, refresh };
}
