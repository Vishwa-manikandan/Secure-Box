"use client";

import * as Menu from "@radix-ui/react-dropdown-menu";
import Link from "next/link";
import { LogOut, Settings } from "lucide-react";

import { api } from "@/lib/client";
import { cn } from "@/lib/utils";

const ITEM =
  "flex w-full cursor-pointer items-center gap-2.5 rounded-xl px-3 py-2.5 text-sm outline-none data-[highlighted]:bg-fill";

export function UserMenu({
  name,
  email,
  className,
}: {
  name: string;
  email: string;
  className?: string;
}) {
  const initials = name
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => [...part][0]?.toUpperCase() ?? "")
    .join("");

  async function signOut() {
    await api("/auth/logout", { method: "POST", auth: false }).catch(() => undefined);
    window.location.assign("/login");
  }

  return (
    <Menu.Root>
      <Menu.Trigger
        aria-label="Your account"
        className={cn(
          "surface-orange grid h-12 w-12 shrink-0 place-items-center rounded-[16px] text-sm font-semibold text-white [text-shadow:0_1px_2px_rgba(0,0,0,.35)]",
          className,
        )}
      >
        {initials}
      </Menu.Trigger>
      <Menu.Portal>
        <Menu.Content
          sideOffset={10}
          align="end"
          collisionPadding={16}
          className="z-50 w-60 rounded-[20px] border border-white bg-white p-1.5 shadow-overlay"
        >
          <div className="px-3 pb-2 pt-2.5">
            <p className="truncate text-sm font-medium">{name}</p>
            <p className="truncate text-xs text-muted">{email}</p>
          </div>
          <Menu.Item asChild>
            <Link href="/settings" className={ITEM}>
              <Settings className="h-4 w-4" aria-hidden />
              Settings
            </Link>
          </Menu.Item>
          <Menu.Item className={ITEM} onSelect={() => void signOut()}>
            <LogOut className="h-4 w-4" aria-hidden />
            Sign out
          </Menu.Item>
        </Menu.Content>
      </Menu.Portal>
    </Menu.Root>
  );
}
