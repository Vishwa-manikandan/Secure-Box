"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";

/** Reload the page data while something on it is still running. */
export function AutoRefresh({ active }: { active: boolean }) {
  const router = useRouter();
  useEffect(() => {
    if (!active) return;
    const timer = window.setInterval(() => router.refresh(), 1000);
    return () => window.clearInterval(timer);
  }, [active, router]);
  return null;
}
