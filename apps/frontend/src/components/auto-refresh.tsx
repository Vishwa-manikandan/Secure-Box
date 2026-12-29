"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useTransition } from "react";

const FAST_MS = 1_000;
const SLOW_MS = 4_000;
const FAST_REFRESHES = 20;

/**
 * Reload the page data while something on it is still running. It waits for one
 * answer before it asks again, slows down on long scans, and rests in a hidden tab.
 */
export function AutoRefresh({ active }: { active: boolean }) {
  const router = useRouter();
  const [pending, startTransition] = useTransition();
  const count = useRef(0);

  useEffect(() => {
    if (!active) count.current = 0;
    if (!active || pending) return;
    const refresh = () => {
      if (document.hidden) return;
      count.current += 1;
      startTransition(() => router.refresh());
    };
    const timer = window.setTimeout(refresh, count.current < FAST_REFRESHES ? FAST_MS : SLOW_MS);
    document.addEventListener("visibilitychange", refresh);
    return () => {
      window.clearTimeout(timer);
      document.removeEventListener("visibilitychange", refresh);
    };
  }, [active, pending, router]);
  return null;
}
