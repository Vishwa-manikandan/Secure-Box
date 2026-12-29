"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { isCurrent, NAV } from "@/components/shell/nav";
import { cn } from "@/lib/utils";

export function RailLinks() {
  const pathname = usePathname();
  return (
    <nav aria-label="Main" className="flex flex-col gap-2.5">
      {NAV.map(({ href, label, icon: Icon }) => {
        const current = isCurrent(pathname, href);
        return (
          <Link
            key={href}
            href={href}
            aria-label={label}
            aria-current={current ? "page" : undefined}
            className={cn(
              "group relative grid h-12 w-12 place-items-center rounded-[16px] border border-white transition-colors",
              current ? "bg-white text-ink shadow-pill" : "bg-white/40 text-muted hover:bg-white hover:text-ink",
            )}
          >
            <Icon className="h-5 w-5" strokeWidth={current ? 2.4 : 1.9} aria-hidden />
            <span
              aria-hidden
              className="pointer-events-none absolute left-14 z-20 hidden whitespace-nowrap rounded-full bg-ink px-3 py-1.5 text-xs font-medium text-white group-hover:block group-focus-visible:block"
            >
              {label}
            </span>
          </Link>
        );
      })}
    </nav>
  );
}

export function BottomBar() {
  const pathname = usePathname();
  return (
    <nav
      aria-label="Main"
      className="fixed inset-x-4 bottom-[max(1rem,env(safe-area-inset-bottom))] z-30 mx-auto flex h-16 max-w-md items-center justify-around rounded-full border border-white bg-white/95 px-2 shadow-overlay backdrop-blur md:hidden"
    >
      {NAV.map(({ href, label, icon: Icon }) => {
        const current = isCurrent(pathname, href);
        return (
          <Link
            key={href}
            href={href}
            aria-label={label}
            aria-current={current ? "page" : undefined}
            className={cn(
              "grid h-12 w-12 place-items-center rounded-full",
              current ? "bg-ink text-white" : "text-muted",
            )}
          >
            <Icon className="h-5 w-5" aria-hidden />
          </Link>
        );
      })}
    </nav>
  );
}
