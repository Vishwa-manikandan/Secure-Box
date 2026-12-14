"use client";

import { Check, ChevronsUpDown } from "lucide-react";

import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Badge } from "@/components/ui/badge";
import { useWorkspace } from "@/providers/workspace-provider";
import { cn } from "@/lib/utils";

export function ProjectSwitcher() {
  const { projects, activeProject, setActiveProject } = useWorkspace();

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <button
          type="button"
          className="flex w-full items-center gap-2 rounded-md border border-border bg-white/[0.02] px-2 py-1.5 text-left transition-colors hover:bg-white/[0.04] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/60"
          aria-label={`Switch project. Current project: ${activeProject.name}`}
        >
          <span className="grid h-6 w-6 shrink-0 place-items-center rounded border border-border bg-white/[0.04] text-[10px] font-semibold text-foreground">
            {activeProject.initials}
          </span>
          <span className="min-w-0 flex-1">
            <span className="block truncate text-[12.5px] font-medium leading-4 text-foreground">
              {activeProject.name}
            </span>
            <span className="block truncate text-[10px] leading-3 text-muted-foreground">
              {activeProject.description}
            </span>
          </span>
          <ChevronsUpDown className="h-3.5 w-3.5 shrink-0 text-muted-foreground" aria-hidden />
        </button>
      </DropdownMenuTrigger>

      <DropdownMenuContent align="start" className="w-64">
        <DropdownMenuLabel className="flex items-center justify-between">
          Projects
          <Badge variant="sample">Sample</Badge>
        </DropdownMenuLabel>
        {projects.map((project) => (
          <DropdownMenuItem
            key={project.id}
            onSelect={() => setActiveProject(project.id)}
            className="gap-2.5 py-2"
          >
            <span
              className={cn(
                "grid h-6 w-6 shrink-0 place-items-center rounded border text-[10px] font-semibold",
                project.id === activeProject.id
                  ? "border-primary/30 bg-primary/10 text-primary"
                  : "border-border bg-white/[0.03] text-muted-foreground",
              )}
            >
              {project.initials}
            </span>
            <span className="min-w-0 flex-1">
              <span className="block truncate text-[12.5px] font-medium">{project.name}</span>
              <span className="block truncate text-[10px] text-muted-foreground">
                {project.description}
              </span>
            </span>
            {project.id === activeProject.id ? (
              <Check className="h-3.5 w-3.5 text-primary" aria-hidden />
            ) : null}
          </DropdownMenuItem>
        ))}
        <DropdownMenuSeparator />
        <p className="px-2 py-1.5 text-[10px] leading-4 text-muted-foreground">
          Sample projects. Scans are stored globally and are not yet scoped to a project.
        </p>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
