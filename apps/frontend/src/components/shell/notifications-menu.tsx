"use client";

import Link from "next/link";
import { useState } from "react";
import { Bell } from "lucide-react";

import { DataSourceBadge } from "@/components/ui/data-source-badge";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { DEMO_NOTIFICATIONS } from "@/lib/demo-data";
import { cn } from "@/lib/utils";

export function NotificationsMenu() {
  const [notifications, setNotifications] = useState(DEMO_NOTIFICATIONS);
  const unread = notifications.filter((notification) => notification.unread).length;

  return (
    <Popover>
      <PopoverTrigger asChild>
        <button
          type="button"
          aria-label={`Notifications${unread > 0 ? `, ${unread} unread` : ""}`}
          className="relative grid h-8 w-8 place-items-center rounded-md text-muted-foreground transition-colors hover:bg-white/[0.05] hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/60"
        >
          <Bell className="h-4 w-4" aria-hidden strokeWidth={1.75} />
          {unread > 0 ? (
            <span
              aria-hidden
              className="absolute right-1.5 top-1.5 h-1.5 w-1.5 rounded-full border border-background bg-primary"
            />
          ) : null}
        </button>
      </PopoverTrigger>

      <PopoverContent className="w-[350px] p-0">
        <div className="flex items-center gap-2 border-b border-border px-3 py-2.5">
          <span className="text-xs font-semibold text-foreground">Notifications</span>
          <DataSourceBadge kind="sample" />
          <button
            type="button"
            disabled={unread === 0}
            onClick={() =>
              setNotifications((current) =>
                current.map((notification) => ({ ...notification, unread: false })),
              )
            }
            className="ml-auto text-[10.5px] text-muted-foreground transition-colors hover:text-foreground disabled:pointer-events-none disabled:opacity-40"
          >
            Mark all read
          </button>
        </div>

        <ul className="max-h-[320px] overflow-y-auto">
          {notifications.map((notification) => (
            <li
              key={notification.id}
              className="flex gap-2.5 border-b border-border/60 px-3 py-2.5 last:border-b-0"
            >
              <span
                aria-hidden
                className={cn(
                  "mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full",
                  notification.unread ? "bg-primary" : "border border-border bg-transparent",
                )}
              />
              <div className="min-w-0">
                <p className="text-[12px] font-medium leading-4 text-foreground">
                  {notification.title}
                </p>
                <p className="mt-0.5 text-[11px] leading-4 text-muted-foreground">
                  {notification.description}
                </p>
                <p className="mt-1 text-[10px] text-muted-foreground/70">
                  {notification.time} ago
                </p>
              </div>
            </li>
          ))}
        </ul>

        <div className="border-t border-border px-3 py-2 text-[10px] leading-4 text-muted-foreground">
          Sample notifications. Real alerts arrive with connected repositories.
        </div>
        <div className="border-t border-border px-3 py-2">
          <Link
            href="/settings"
            className="text-[11px] text-muted-foreground no-underline transition-colors hover:text-foreground"
          >
            Notification settings
          </Link>
        </div>
      </PopoverContent>
    </Popover>
  );
}
