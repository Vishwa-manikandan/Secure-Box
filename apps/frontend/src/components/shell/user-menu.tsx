"use client";

import Link from "next/link";
import { BookOpen, ExternalLink, Keyboard, Settings } from "lucide-react";

import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";

export function UserMenu() {
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <button
          type="button"
          aria-label="Open workspace menu"
          className="grid h-8 w-8 place-items-center rounded-full border border-border bg-surface-elevated text-[10px] font-semibold text-foreground transition-colors hover:bg-white/[0.06] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/60"
        >
          SB
        </button>
      </DropdownMenuTrigger>

      <DropdownMenuContent align="end" className="w-60">
        <DropdownMenuLabel>Workspace</DropdownMenuLabel>
        <div className="-mt-1 px-2 pb-1.5">
          <p className="text-[12.5px] font-medium text-foreground">Securebox</p>
          <p className="text-[10px] text-muted-foreground">Local mode · no sign-in</p>
        </div>
        <DropdownMenuSeparator />
        <DropdownMenuItem asChild>
          <Link href="/settings">
            <Settings aria-hidden />
            Settings
          </Link>
        </DropdownMenuItem>
        <DropdownMenuItem asChild>
          <Link href="/settings#shortcuts">
            <Keyboard aria-hidden />
            Keyboard shortcuts
          </Link>
        </DropdownMenuItem>
        <DropdownMenuItem asChild>
          <a
            href="https://github.com/Vishwa-manikandan/Secure-Box"
            target="_blank"
            rel="noreferrer"
          >
            <BookOpen aria-hidden />
            Documentation
            <ExternalLink className="ml-auto text-muted-foreground" aria-hidden />
          </a>
        </DropdownMenuItem>
        <DropdownMenuSeparator />
        <p className="px-2 py-1 text-[10px] leading-4 text-muted-foreground">
          Authentication is not enabled in this phase.
        </p>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
