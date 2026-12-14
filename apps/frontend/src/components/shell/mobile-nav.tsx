"use client";

import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogTitle,
} from "@/components/ui/dialog";
import { SidebarContent } from "@/components/shell/sidebar";

export function MobileNav({
  open,
  onOpenChange,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent
        hideClose
        className="left-0 top-0 h-dvh max-h-none w-[284px] max-w-none translate-x-0 translate-y-0 grid-rows-[1fr] gap-0 rounded-none border-0 border-r border-border p-0"
      >
        <DialogTitle className="sr-only">Navigation</DialogTitle>
        <DialogDescription className="sr-only">
          Primary workspace navigation and project switcher.
        </DialogDescription>
        <SidebarContent mobile onNavigate={() => onOpenChange(false)} />
      </DialogContent>
    </Dialog>
  );
}
