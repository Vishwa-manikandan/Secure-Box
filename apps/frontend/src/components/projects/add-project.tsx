"use client";

import { useRouter } from "next/navigation";
import { useRef, useState } from "react";
import { FileArchive, FolderGit2, Loader2, Plus } from "lucide-react";

import { Button, type ButtonProps } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Notice } from "@/components/ui/primitives";
import { formatBytes, type AuthOptions, type ScanSummary } from "@/lib/api";
import { api, messageOf } from "@/lib/client";
import { cn } from "@/lib/utils";

type Source = "github" | "upload" | "server";

export function AddProject({
  options,
  variant,
  size,
}: { options: AuthOptions } & Pick<ButtonProps, "variant" | "size">) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button variant={variant} size={size} onClick={() => setOpen(true)}>
        <Plus aria-hidden />
        Add project
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Add a project</DialogTitle>
            <DialogDescription>
              Securebox keeps a private copy, reads it and shows what to fix. Your code is never
              run or changed.
            </DialogDescription>
          </DialogHeader>
          <AddProjectForm options={options} />
        </DialogContent>
      </Dialog>
    </>
  );
}

function AddProjectForm({ options }: { options: AuthOptions }) {
  const router = useRouter();
  const [source, setSource] = useState<Source>(options.github_enabled ? "github" : "upload");
  const [repository, setRepository] = useState("");
  const [branch, setBranch] = useState("");
  const [name, setName] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [target, setTarget] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const picker = useRef<HTMLInputElement>(null);

  const sources = [
    { id: "github" as const, label: "GitHub", icon: FolderGit2, shown: options.github_enabled },
    { id: "upload" as const, label: "ZIP file", icon: FileArchive, shown: true },
    { id: "server" as const, label: "Server folder", icon: FolderGit2, shown: options.local_scan_enabled },
  ].filter((item) => item.shown);

  const ready =
    source === "github" ? repository.trim() : source === "upload" ? file && name.trim() : target.trim();

  function choose(next: File | null) {
    setError(null);
    if (next && next.size > options.max_upload_bytes) {
      setFile(null);
      setError(`This ZIP is larger than ${formatBytes(options.max_upload_bytes)}.`);
      return;
    }
    setFile(next);
    if (next && !name.trim()) setName(next.name.replace(/\.zip$/i, ""));
  }

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setPending(true);
    setError(null);
    try {
      let scan: ScanSummary;
      if (source === "github") {
        const result = await api<{ scan: ScanSummary }>("/projects/import", {
          method: "POST",
          json: { repository, ref: branch.trim() || null },
        });
        scan = result.scan;
      } else if (source === "upload" && file) {
        const result = await api<{ scan: ScanSummary }>(
          `/projects/upload?name=${encodeURIComponent(name.trim())}`,
          { method: "POST", body: file },
        );
        scan = result.scan;
      } else {
        scan = await api<ScanSummary>("/scans", { method: "POST", json: { target } });
      }
      router.push(`/scans/${scan.id}`);
    } catch (reason) {
      setError(messageOf(reason));
      setPending(false);
    }
  }

  return (
    <form onSubmit={submit} className="mt-5 space-y-4">
      {sources.length > 1 ? (
        <div role="radiogroup" aria-label="Where is the code?" className="flex gap-1 rounded-full bg-fill p-1">
          {sources.map(({ id, label, icon: Icon }) => (
            <label
              key={id}
              className={cn(
                "flex h-10 flex-1 cursor-pointer items-center justify-center gap-2 rounded-full text-[13px] font-medium has-[:focus-visible]:outline has-[:focus-visible]:outline-2",
                source === id ? "bg-white shadow-pill" : "text-muted",
              )}
            >
              <input
                type="radio"
                name="source"
                value={id}
                checked={source === id}
                onChange={() => {
                  setSource(id);
                  setError(null);
                }}
                className="sr-only"
              />
              <Icon className="h-4 w-4" aria-hidden />
              {label}
            </label>
          ))}
        </div>
      ) : null}

      {source === "github" ? (
        <>
          <div>
            <label htmlFor="repository" className="label">Repository</label>
            <input id="repository" className="field" value={repository} onChange={(event) => setRepository(event.target.value)} placeholder="owner/name or a GitHub link" autoComplete="off" autoCapitalize="none" spellCheck={false} />
          </div>
          <div>
            <label htmlFor="branch" className="label">
              Branch <span className="font-normal text-muted">(optional)</span>
            </label>
            <input id="branch" className="field" value={branch} onChange={(event) => setBranch(event.target.value)} placeholder="Default branch" autoComplete="off" autoCapitalize="none" spellCheck={false} />
          </div>
          <p className="text-[13px] leading-5 text-muted">
            Public repositories work right away.
            {options.private_repositories
              ? " For private ones, connect a GitHub token in Settings first."
              : " For a private one, upload a ZIP."}
          </p>
        </>
      ) : null}

      {source === "upload" ? (
        <>
          <div>
            <label htmlFor="project-name" className="label">Project name</label>
            <input id="project-name" className="field" value={name} maxLength={255} onChange={(event) => setName(event.target.value)} placeholder="Shop API" />
          </div>
          <button
            type="button"
            onClick={() => picker.current?.click()}
            onDragOver={(event) => event.preventDefault()}
            onDrop={(event) => {
              event.preventDefault();
              choose(event.dataTransfer.files[0] ?? null);
            }}
            className="flex w-full flex-col items-center gap-1 rounded-[20px] border-2 border-dashed border-[#cfd0d5] bg-white px-4 py-7 text-center hover:border-ink"
          >
            <FileArchive className="mb-1 h-5 w-5" aria-hidden />
            <span className="max-w-full truncate font-medium">
              {file ? file.name : "Choose a ZIP or drop it here"}
            </span>
            <span className="text-xs text-muted">
              {file ? formatBytes(file.size) : `Up to ${formatBytes(options.max_upload_bytes)}`}
            </span>
          </button>
          <input ref={picker} type="file" accept=".zip,application/zip" aria-label="ZIP file" className="sr-only" tabIndex={-1} onChange={(event) => choose(event.target.files?.[0] ?? null)} />
        </>
      ) : null}

      {source === "server" ? (
        <div>
          <label htmlFor="target" className="label">Folder on the server</label>
          <input id="target" className="field font-mono" value={target} onChange={(event) => setTarget(event.target.value)} placeholder="services/api" autoComplete="off" spellCheck={false} />
        </div>
      ) : null}

      {options.package_check_enabled ? (
        <p className="text-xs leading-5 text-muted">
          Your code stays on this server. Only the names and versions of the packages it uses are
          sent to{" "}
          <a href="https://osv.dev" target="_blank" rel="noreferrer" className="underline underline-offset-2">
            osv.dev
          </a>
          , a public database of known vulnerabilities.
        </p>
      ) : null}
      {error ? <Notice>{error}</Notice> : null}
      <Button type="submit" className="w-full" disabled={pending || !ready}>
        {pending ? <Loader2 className="animate-spin" aria-hidden /> : null}
        {pending ? (source === "github" ? "Importing…" : "Uploading…") : "Add and scan"}
      </Button>
    </form>
  );
}
