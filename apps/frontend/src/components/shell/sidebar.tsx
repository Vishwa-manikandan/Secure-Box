"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { ShieldCheck, X } from "lucide-react";

import { ApiStatus } from "@/components/shell/api-status";
import { ProjectSwitcher } from "@/components/shell/project-switcher";
import { DialogClose } from "@/components/ui/dialog";
import { NAV_GROUPS, SETTINGS_ITEM, type NavItem } from "@/lib/navigation";
import { cn } from "@/lib/utils";

function isActive(pathname: string, item: NavItem): boolean {
  if (item.href === "/") return pathname === "/";
  return pathname === item.href || pathname.startsWith(`${item.href}/`);
}

export function SidebarContent({
  onNavigate,
  mobile = false,
}: {
  onNavigate?: () => void;
  mobile?: boolean;
}) {
  const pathname = usePathname();

  return (
    <div className="flex h-full flex-col bg-[#090a0d]">
      <div className="flex h-14 shrink-0 items-center gap-2.5 border-b border-border/70 px-4">
        <Link
          href="/"
          onClick={onNavigate}
          className="flex items-center gap-2.5 no-underline"
          aria-label="Securebox home"
        >
          <span className="grid h-7 w-7 place-items-center rounded-md border border-primary/25 bg-primary/[0.08] text-primary">
            <ShieldCheck className="h-4 w-4" aria-hidden strokeWidth={1.9} />
          </span>
          <span className="text-[13.5px] font-semibold tracking-tight text-foreground">
            Securebox
          </span>
        </Link>
        {mobile ? (
          <DialogClose asChild>
            <button
              type="button"
              aria-label="Close navigation"
              className="ml-auto grid h-7 w-7 place-items-center rounded text-muted-foreground hover:bg-white/[0.06] hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/60"
            >
              <X className="h-4 w-4" aria-hidden />
            </button>
          </DialogClose>
        ) : (
          <span className="ml-auto rounded border border-border px-1.5 py-0.5 font-mono text-[10px] text-muted-foreground">
            v0.1
          </span>
        )}
      </div>

      <div className="px-3 pt-3">
        <ProjectSwitcher />
      </div>

      <nav aria-label="Main" className="min-h-0 flex-1 overflow-y-auto px-3 py-4">
        {NAV_GROUPS.map((group) => (
          <div key={group.label} className="mb-5 last:mb-0">
            <p className="mb-1.5 px-2.5 text-[10px] font-medium uppercase tracking-label text-muted-foreground/70">
              {group.label}
            </p>
            <ul className="space-y-0.5">
              {group.items.map((item) => {
                const active = isActive(pathname, item);
                return (
                  <li key={item.href}>
                    <Link
                      href={item.href}
                      onClick={onNavigate}
                      aria-current={active ? "page" : undefined}
                      className={cn("nav-item", active && "nav-item-active")}
                    >
                      <item.icon
                        className={cn(
                          "h-4 w-4 shrink-0",
                          active ? "text-primary" : "text-muted-foreground",
                        )}
                        aria-hidden
                        strokeWidth={1.75}
                      />
                      <span>{item.label}</span>
                    </Link>
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
      </nav>

      <div className="shrink-0 border-t border-border/70 p-3">
        <Link
          href={SETTINGS_ITEM.href}
          onClick={onNavigate}
          aria-current={isActive(pathname, SETTINGS_ITEM) ? "page" : undefined}
          className={cn("nav-item", isActive(pathname, SETTINGS_ITEM) && "nav-item-active")}
        >
          <SETTINGS_ITEM.icon
            className={cn(
              "h-4 w-4 shrink-0",
              isActive(pathname, SETTINGS_ITEM) ? "text-primary" : "text-muted-foreground",
            )}
            aria-hidden
            strokeWidth={1.75}
          />
          <span>{SETTINGS_ITEM.label}</span>
        </Link>

        <div className="mt-2 flex items-center justify-between px-2 py-1">
          <ApiStatus />
          <span className="font-mono text-[10px] text-muted-foreground/60">Phase 1</span>
        </div>
      </div>
    </div>
  );
}

export function DesktopSidebar() {
  return (
    <aside className="fixed inset-y-0 left-0 z-40 hidden w-64 border-r border-border/70 lg:block">
      <SidebarContent />
    </aside>
  );
}
