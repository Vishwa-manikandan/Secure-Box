"use client";

import { useEffect, useState } from "react";

export function Greeting({ name }: { name: string }) {
  const [now, setNow] = useState<Date | null>(null);
  useEffect(() => setNow(new Date()), []);
  const hour = now?.getHours() ?? 12;
  const part = hour < 5 || hour >= 18 ? "evening" : hour < 12 ? "morning" : "afternoon";
  return (
    <div className="min-w-0">
      <p className="text-[13px] text-muted">
        {now?.toLocaleDateString("en", { weekday: "long", day: "numeric", month: "long" }) ??
          "\u00a0"}
      </p>
      <h1 className="truncate text-[26px] font-light leading-tight tracking-[-0.045em] min-[430px]:text-[32px] sm:text-[42px]">
        {now ? `Good ${part}` : "Hello"}, {name}
      </h1>
    </div>
  );
}
