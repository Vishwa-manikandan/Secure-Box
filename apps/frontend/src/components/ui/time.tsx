"use client";

import { useEffect, useState } from "react";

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
  const [text, setText] = useState("\u00a0");
  useEffect(() => {
    const date = new Date(value);
    setText(
      style === "relative"
        ? relative(date)
        : date.toLocaleString("en", { dateStyle: "medium", timeStyle: "short" }),
    );
  }, [style, value]);
  return <time dateTime={value}>{text}</time>;
}
