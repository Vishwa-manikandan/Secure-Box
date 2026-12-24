"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";

import { isActive, type ScanSummary } from "@/lib/api";
import { api } from "@/lib/client";

const FIRST_CHECK = 400;
const INTERVAL = 1500;

/**
 * Keep a page current while the given scans run.
 *
 * `router.refresh()` right after a navigation can fetch the new page without
 * showing it (seen in about 1 of 10 quick scans on Next.js 15.5). So this also
 * asks for the scan itself. When the scan has ended and the page still shows it
 * as running one check later, the page is loaded again.
 */
export function AutoRefresh({ scans }: { scans: string[] }) {
  const router = useRouter();
  const key = scans.join(",");
  useEffect(() => {
    if (!key) return;
    let stopped = false;
    let ended = false;
    let timer: number;
    const check = async () => {
      // A reload would close an open dialog and lose what was typed in it.
      if (ended && !document.querySelector("[role=dialog]")) {
        window.location.reload();
        return;
      }
      const states = await Promise.all(
        key.split(",").map((id) => api<ScanSummary>(`/scans/${id}`).catch(() => null)),
      );
      if (stopped) return;
      ended = states.some((scan) => scan !== null && !isActive(scan.status));
      router.refresh();
      timer = window.setTimeout(check, INTERVAL);
    };
    timer = window.setTimeout(check, FIRST_CHECK);
    return () => {
      stopped = true;
      window.clearTimeout(timer);
    };
  }, [key, router]);
  return null;
}
