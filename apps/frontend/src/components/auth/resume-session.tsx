"use client";

import { useEffect } from "react";

import { safeNext } from "@/lib/api";
import { refreshSession } from "@/lib/client";

export function ResumeSession({ next }: { next?: string }) {
  useEffect(() => {
    const destination = safeNext(next);
    void refreshSession().then((ok) => {
      const login = destination === "/" ? "/login" : `/login?next=${encodeURIComponent(destination)}`;
      window.location.replace(ok ? destination : login);
    });
  }, [next]);
  return <p role="status" className="text-center text-muted">Signing you back in…</p>;
}
