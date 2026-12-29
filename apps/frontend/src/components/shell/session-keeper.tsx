"use client";

import { useEffect } from "react";

import { refreshSession } from "@/lib/client";

const INTERVAL = 8 * 60_000;

/** Renew the 15-minute access cookie while the app is open. */
export function SessionKeeper() {
  useEffect(() => {
    let last = Date.now();
    const renew = () => {
      if (document.visibilityState !== "visible" || Date.now() - last < INTERVAL) return;
      last = Date.now();
      void refreshSession();
    };
    const timer = window.setInterval(renew, 30_000);
    document.addEventListener("visibilitychange", renew);
    return () => {
      window.clearInterval(timer);
      document.removeEventListener("visibilitychange", renew);
    };
  }, []);
  return null;
}
