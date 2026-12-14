"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { GlobalSearch } from "@/components/shell/global-search";
import { MobileNav } from "@/components/shell/mobile-nav";
import { DesktopSidebar } from "@/components/shell/sidebar";
import { Topbar } from "@/components/shell/topbar";
import { TooltipProvider } from "@/components/ui/tooltip";

export function AppShell({ children }: { children: React.ReactNode }) {
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [searchOpen, setSearchOpen] = useState(false);

  useEffect(() => {
    function handleKeyDown(event: KeyboardEvent) {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setSearchOpen(true);
      }
    }
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, []);

  return (
    <TooltipProvider delayDuration={200}>
      <div className="min-h-screen bg-background">
        <a href="#main-content" className="skip-link">
          Skip to content
        </a>

        <DesktopSidebar />
        <MobileNav open={mobileNavOpen} onOpenChange={setMobileNavOpen} />

        <div className="flex min-h-screen flex-col lg:pl-64">
          <Topbar
            onOpenMobileNav={() => setMobileNavOpen(true)}
            onOpenSearch={() => setSearchOpen(true)}
          />

          <main
            id="main-content"
            className="mx-auto w-full max-w-[1440px] flex-1 px-4 py-6 sm:px-6 lg:px-8 lg:py-8"
          >
            {children}
          </main>

          <footer className="mx-auto flex w-full max-w-[1440px] flex-wrap items-center gap-x-2 gap-y-1 px-4 pb-6 text-[10.5px] text-muted-foreground sm:px-6 lg:px-8">
            <span>Securebox 0.1.0 · Phase 1</span>
            <span aria-hidden className="text-border">
              /
            </span>
            <span>Static analysis only. Repository code is never executed.</span>
            <Link
              href="/rules"
              className="ml-auto text-muted-foreground no-underline transition-colors hover:text-foreground"
            >
              Rule catalog
            </Link>
          </footer>
        </div>

        <GlobalSearch open={searchOpen} onOpenChange={setSearchOpen} />
      </div>
    </TooltipProvider>
  );
}
