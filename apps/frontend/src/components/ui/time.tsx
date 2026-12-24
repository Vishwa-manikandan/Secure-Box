"use client";

import { useHydrated } from "@/lib/hydrated";

const RELATIVE = new Intl.RelativeTimeFormat("en", { numeric: "auto" });

function relative(date: Date): string {
  const minutes = Math.round((date.getTime() - Date.now()) / 60_000);
  if (minutes === 0) return "just now";
  if (Math.abs(minutes) < 60) return RELATIVE.format(minutes, "minute");
  const hours = Math.round(minutes / 60);
  if (Math.abs(hours) < 24) return RELATIVE.format(hours, "hour");
  const days = Math.round(hours / 24);
  if (Math.abs(days) < 30) return RELATIVE.format(days, "day");
  return date.toLocaleDateString("en", { dateStyle: "medium" });
}

/** A time in the reader's own time zone, which only the browser knows. */
export function Time({ value, style = "full" }: { value: string; style?: "full" | "relative" }) {
  const hydrated = useHydrated();
  const date = new Date(value);
  const text =
    style === "relative"
      ? relative(date)
      : date.toLocaleString("en", { dateStyle: "medium", timeStyle: "short" });
  return <time dateTime={value}>{hydrated ? text : "\u00a0"}</time>;
}
