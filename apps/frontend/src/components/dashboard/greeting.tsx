"use client";

import { useHydrated } from "@/lib/hydrated";

export function Greeting({ name }: { name: string }) {
  const now = useHydrated() ? new Date() : null;
  const hour = now?.getHours() ?? 12;
  const part = hour < 5 || hour >= 18 ? "evening" : hour < 12 ? "morning" : "afternoon";
  return (
    <div className="min-w-0">
      <p className="text-[13px] text-muted">
        {now?.toLocaleDateString("en", { weekday: "long", day: "numeric", month: "long" }) ??
          "\u00a0"}
      </p>
      <h1 className="line-clamp-2 text-[22px] font-light leading-tight tracking-[-0.04em] [overflow-wrap:anywhere] min-[430px]:text-[30px] sm:line-clamp-1 sm:text-[42px]">
        <span className={now ? undefined : "invisible"}>
          Good {part}, {name}
        </span>
      </h1>
    </div>
  );
}
