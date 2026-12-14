"use client";

import { usePathname } from "next/navigation";
import { ChevronRight, Menu, Search } from "lucide-react";

import { NotificationsMenu } from "@/components/shell/notifications-menu";
import { UserMenu } from "@/components/shell/user-menu";
import { Kbd } from "@/components/ui/kbd";
import { breadcrumbFor } from "@/lib/navigation";

export function Topbar({
  onOpenMobileNav,
  onOpenSearch,
}: {
  onOpenMobileNav: () => void;
  onOpenSearch: () => void;
}) {
  const pathname = usePathname();
  const { parent, current } = breadcrumbFor(pathname);

  return (
    <header className="sticky top-0 z-30 flex h-14 items-center gap-3 border-b border-border/70 bg-background/85 px-4 backdrop-blur-md sm:px-6 lg:px-8">
      <button
        type="button"
        onClick={onOpenMobileNav}
        aria-label="Open navigation"
        className="grid h-8 w-8 place-items-center rounded-md text-muted-foreground transition-colors hover:bg-white/[0.05] hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/60 lg:hidden"
      >
        <Menu className="h-4 w-4" aria-hidden />
      </button>

      <div className="flex min-w-0 items-center gap-1.5 text-[12.5px]">
        <span className="hidden text-muted-foreground sm:inline">Securebox</span>
        <ChevronRight
          className="hidden h-3 w-3 shrink-0 text-muted-foreground/50 sm:block"
          aria-hidden
        />
        {parent ? (
          <>
            <span className="hidden text-muted-foreground md:inline">{parent.label}</span>
            <ChevronRight
              className="hidden h-3 w-3 shrink-0 text-muted-foreground/50 md:block"
              aria-hidden
            />
          </>
        ) : null}
        <span className="truncate font-medium text-foreground">{current}</span>
      </div>

      <div className="ml-auto flex items-center gap-1">
        <button
          type="button"
          onClick={onOpenSearch}
          aria-label="Search pages, actions and scans"
          className="mr-1 hidden h-8 w-56 items-center gap-2 rounded-md border border-border bg-surface px-2.5 text-left text-xs text-muted-foreground transition-colors hover:bg-surface-elevated hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/60 md:flex xl:w-64"
        >
          <Search className="h-3.5 w-3.5 shrink-0" aria-hidden />
          <span className="flex-1 truncate">Search…</span>
          <Kbd>Ctrl K</Kbd>
        </button>
        <button
          type="button"
          onClick={onOpenSearch}
          aria-label="Search"
          className="grid h-8 w-8 place-items-center rounded-md text-muted-foreground transition-colors hover:bg-white/[0.05] hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/60 md:hidden"
        >
          <Search className="h-4 w-4" aria-hidden strokeWidth={1.75} />
        </button>

        <NotificationsMenu />
        <div className="ml-0.5">
          <UserMenu />
        </div>
      </div>
    </header>
  );
}
