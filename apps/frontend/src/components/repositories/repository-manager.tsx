"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { FolderGit2, GitBranch, Loader2, RefreshCw } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { formatDate, type Project } from "@/lib/api";

export function RepositoryManager({ projects }: { projects: Project[] }) {
  const router = useRouter();
  const [repository, setRepository] = useState("");
  const [ref, setRef] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const [syncing, setSyncing] = useState<number | null>(null);

  async function importRepository(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setMessage(null);
    setPending(true);
    try {
      const response = await fetch("/api/securebox/projects/import", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          repository,
          ref: ref.trim() || null,
          scan: true,
        }),
      });
      const payload = (await response.json().catch(() => null)) as
        | { project?: Project; error?: { message?: string } }
        | null;
      if (!response.ok || !payload?.project) {
        setError(payload?.error?.message ?? `Import failed with HTTP ${response.status}.`);
        return;
      }
      setMessage(`Imported ${payload.project.repository_name ?? repository}. A scan has started.`);
      setRepository("");
      setRef("");
      router.refresh();
    } catch {
      setError("Could not reach the Securebox API. Is the backend running?");
    } finally {
      setPending(false);
    }
  }

  async function sync(project: Project) {
    setError(null);
    setMessage(null);
    setSyncing(project.id);
    try {
      const response = await fetch(`/api/securebox/projects/${project.id}/sync`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ scan: true }),
      });
      const payload = (await response.json().catch(() => null)) as
        | { error?: { message?: string } }
        | null;
      if (!response.ok) {
        setError(payload?.error?.message ?? `Sync failed with HTTP ${response.status}.`);
        return;
      }
      setMessage(`Synchronized ${project.repository_name ?? project.name}. A scan has started.`);
      router.refresh();
    } catch {
      setError("Could not reach the Securebox API. Is the backend running?");
    } finally {
      setSyncing(null);
    }
  }

  return (
    <div className="space-y-5">
      <form
        onSubmit={importRepository}
        aria-label="Import a GitHub repository"
        className="rounded-lg border border-border bg-surface p-4"
      >
        <div className="grid gap-3 md:grid-cols-[minmax(0,2fr)_minmax(0,1fr)_auto] md:items-end">
          <div className="space-y-2">
            <label htmlFor="repository" className="text-[12px] font-medium">
              GitHub repository
            </label>
            <Input
              id="repository"
              value={repository}
              onChange={(event) => setRepository(event.target.value)}
              placeholder="owner/repository"
              required
              autoComplete="off"
              spellCheck={false}
              className="font-mono text-[12px]"
            />
          </div>
          <div className="space-y-2">
            <label htmlFor="ref" className="text-[12px] font-medium">
              Branch or tag <span className="font-normal text-muted-foreground">(optional)</span>
            </label>
            <Input
              id="ref"
              value={ref}
              onChange={(event) => setRef(event.target.value)}
              placeholder="main"
              autoComplete="off"
              spellCheck={false}
              className="font-mono text-[12px]"
            />
          </div>
          <Button type="submit" disabled={pending || !repository.trim()}>
            {pending ? <Loader2 className="animate-spin" aria-hidden /> : <FolderGit2 aria-hidden />}
            {pending ? "Importing…" : "Import and scan"}
          </Button>
        </div>
        <p className="mt-2 text-[11px] text-muted-foreground">
          Securebox downloads a copy into its managed projects directory. Your GitHub token stays
          on the server. Public repositories need no token.
        </p>
      </form>

      {error ? (
        <p
          role="alert"
          className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-[12px] text-red-300"
        >
          {error}
        </p>
      ) : null}
      {message ? (
        <p className="rounded-md border border-emerald-500/25 bg-emerald-500/10 px-3 py-2 text-[12px] text-emerald-200">
          {message}
        </p>
      ) : null}

      {projects.length === 0 ? (
        <div className="rounded-lg border border-border bg-surface px-6 py-12 text-center">
          <FolderGit2 className="mx-auto h-5 w-5 text-muted-foreground" aria-hidden />
          <p className="mt-3 text-[13px] font-medium">No repositories imported</p>
          <p className="mx-auto mt-1.5 max-w-sm text-[11.5px] leading-5 text-muted-foreground">
            Import a GitHub repository above. Securebox stores a copy, scans it, and can
            synchronize it again when the branch changes.
          </p>
        </div>
      ) : (
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {projects.map((project) => (
            <div
              key={project.id}
              className="flex flex-col justify-between gap-3 rounded-lg border border-border bg-surface p-4"
            >
              <div>
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <p className="truncate text-[12.5px] font-medium">{project.name}</p>
                    <p className="truncate font-mono text-[10px] text-muted-foreground">
                      {project.repository_name ?? project.repository_path}
                    </p>
                  </div>
                  <Badge variant={project.last_sync_error ? "danger" : "success"}>
                    {project.last_sync_error ? "Sync error" : "Imported"}
                  </Badge>
                </div>
                <div className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-1 text-[10.5px] text-muted-foreground">
                  <span className="flex items-center gap-1">
                    <GitBranch className="h-3 w-3" aria-hidden />
                    <span className="font-mono">{project.default_branch ?? "main"}</span>
                  </span>
                  <span className="font-mono">
                    {project.last_commit_sha ? project.last_commit_sha.slice(0, 7) : "—"}
                  </span>
                  <span>Synced {formatDate(project.last_synced_at)}</span>
                </div>
                {project.last_sync_error ? (
                  <p className="mt-2 line-clamp-2 text-[10.5px] leading-4 text-red-300">
                    {project.last_sync_error}
                  </p>
                ) : null}
              </div>
              <div className="flex items-center justify-between gap-2 border-t border-border/60 pt-2.5">
                <Link
                  href="/scans"
                  className={buttonVariants({ variant: "ghost", size: "sm" })}
                >
                  Scan history
                </Link>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => sync(project)}
                  disabled={syncing === project.id}
                >
                  {syncing === project.id ? (
                    <Loader2 className="animate-spin" aria-hidden />
                  ) : (
                    <RefreshCw aria-hidden />
                  )}
                  Sync
                </Button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
