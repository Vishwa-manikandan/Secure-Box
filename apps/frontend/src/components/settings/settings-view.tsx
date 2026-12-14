"use client";

import Link from "next/link";
import { useState } from "react";
import { Check, RotateCcw } from "lucide-react";

import { PageHeader } from "@/components/page-header";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ConfirmationDialog } from "@/components/ui/confirmation-dialog";
import { Kbd } from "@/components/ui/kbd";
import { Switch } from "@/components/ui/switch";
import { useWorkspace } from "@/providers/workspace-provider";

const SHORTCUTS: { keys: string[]; label: string }[] = [
  { keys: ["Ctrl", "K"], label: "Open global search" },
  { keys: ["↑", "↓"], label: "Move through search results" },
  { keys: ["Enter"], label: "Open the highlighted result" },
  { keys: ["Esc"], label: "Close a dialog or search" },
  { keys: ["Tab"], label: "Move focus between controls" },
];

export function SettingsView() {
  const {
    activeProject,
    density,
    setDensity,
    reduceMotion,
    setReduceMotion,
    resetLocalState,
    hydrated,
  } = useWorkspace();
  const [confirmOpen, setConfirmOpen] = useState(false);

  return (
    <div className="space-y-5">
      <PageHeader
        title="Settings"
        description="Local workspace preferences. Nothing here changes scanner behavior or scans the repository."
      />

      <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_320px]">
        <div className="space-y-5">
          <Card>
            <CardHeader>
              <CardTitle>Appearance</CardTitle>
            </CardHeader>
            <CardContent className="divide-y divide-border">
              <div className="flex items-start justify-between gap-4 py-3 first:pt-0">
                <div>
                  <p className="text-[12.5px] font-medium text-foreground">Compact density</p>
                  <p className="mt-1 text-[11px] leading-4 text-muted-foreground">
                    Tighten table rows and list spacing across the workspace.
                  </p>
                </div>
                <Switch
                  aria-label="Compact density"
                  checked={density === "compact"}
                  onCheckedChange={(checked) => setDensity(checked ? "compact" : "comfortable")}
                />
              </div>
              <div className="flex items-start justify-between gap-4 py-3 last:pb-0">
                <div>
                  <p className="text-[12.5px] font-medium text-foreground">Reduce motion</p>
                  <p className="mt-1 text-[11px] leading-4 text-muted-foreground">
                    Disable transitions and animated progress where possible.
                  </p>
                </div>
                <Switch
                  aria-label="Reduce motion"
                  checked={reduceMotion}
                  onCheckedChange={setReduceMotion}
                />
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Workspace</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              <div className="flex items-center justify-between gap-3 rounded-md border border-border bg-white/[0.015] px-3 py-2.5">
                <div className="min-w-0">
                  <p className="truncate text-[12.5px] font-medium text-foreground">
                    {hydrated ? activeProject.name : "Securebox Core"}
                  </p>
                  <p className="mt-0.5 text-[10.5px] text-muted-foreground">
                    Active project · selected in the sidebar
                  </p>
                </div>
                <span className="shrink-0 rounded border border-border px-1.5 py-0.5 font-mono text-[9.5px] uppercase tracking-label text-muted-foreground">
                  Demo
                </span>
              </div>
              <p className="text-[11px] leading-5 text-muted-foreground">
                Projects are local UI context for layout development. They do not scope scans,
                findings or rule decisions — scan data is always the full local database.
              </p>
              <Link
                href="/repositories"
                className="text-[11px] font-medium text-primary no-underline hover:underline"
              >
                Repository connections
              </Link>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Keyboard shortcuts</CardTitle>
            </CardHeader>
            <CardContent>
              <dl className="divide-y divide-border">
                {SHORTCUTS.map((shortcut) => (
                  <div
                    key={shortcut.label}
                    className="flex items-center justify-between gap-4 py-2 first:pt-0 last:pb-0"
                  >
                    <dt className="text-[11.5px] text-muted-foreground">{shortcut.label}</dt>
                    <dd className="flex shrink-0 items-center gap-1">
                      {shortcut.keys.map((key) => (
                        <Kbd key={key}>{key}</Kbd>
                      ))}
                    </dd>
                  </div>
                ))}
              </dl>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Local data</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              <p className="text-[11px] leading-5 text-muted-foreground">
                Preferences and the demo project selection are stored in this browser only. Resetting
                does not delete scans, findings or any server data.
              </p>
              <Button variant="outline" size="sm" onClick={() => setConfirmOpen(true)}>
                <RotateCcw aria-hidden />
                Reset local preferences
              </Button>
            </CardContent>
          </Card>
        </div>

        <div className="space-y-5">
          <Card>
            <CardHeader>
              <CardTitle>About</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2.5 text-[11px] leading-5 text-muted-foreground">
              <div className="flex items-center justify-between gap-2">
                <span>Version</span>
                <span className="font-mono text-[10px] text-foreground">0.1.0</span>
              </div>
              <div className="flex items-center justify-between gap-2">
                <span>Mode</span>
                <span className="font-mono text-[10px] text-foreground">Local only</span>
              </div>
              <p className="border-t border-border pt-2.5">
                Securebox reads local files and never executes scanned code. Findings leave the
                scanner with redacted snippets.
              </p>
              <div className="flex flex-wrap gap-2 pt-1">
                <Link href="/rules" className={buttonVariants({ variant: "outline", size: "sm" })}>
                  Rule catalog
                </Link>
                <a
                  href="http://127.0.0.1:8000/docs"
                  target="_blank"
                  rel="noreferrer"
                  className={buttonVariants({ variant: "ghost", size: "sm" })}
                >
                  API docs
                </a>
              </div>
            </CardContent>
          </Card>

          <div className="flex items-center gap-2 rounded-md border border-border bg-white/[0.015] px-3 py-2.5 text-[10.5px] text-muted-foreground">
            <Check className="h-3 w-3 shrink-0 text-primary" aria-hidden />
            Changes save automatically in this browser.
          </div>
        </div>
      </div>

      <ConfirmationDialog
        open={confirmOpen}
        onOpenChange={setConfirmOpen}
        title="Reset local preferences?"
        description="This clears the selected demo project, density and reduced-motion preferences in this browser. Stored scans and findings are not affected."
        confirmLabel="Reset preferences"
        destructive
        onConfirm={resetLocalState}
      />
    </div>
  );
}
