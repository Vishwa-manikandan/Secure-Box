"use client";

import { useRouter } from "next/navigation";
import { useRef, useState } from "react";
import { Loader2, RefreshCw, Trash2, Upload } from "lucide-react";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Notice } from "@/components/ui/primitives";
import type { Project, ScanSummary } from "@/lib/api";
import { api, messageOf } from "@/lib/client";

export function ProjectActions({ project }: { project: Project }) {
  const router = useRouter();
  const [pending, setPending] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const picker = useRef<HTMLInputElement>(null);

  async function run(name: string, action: () => Promise<string>) {
    setPending(name);
    setError(null);
    try {
      router.push(await action());
      router.refresh();
    } catch (reason) {
      setError(messageOf(reason));
      setPending(null);
    }
  }

  const spinner = <Loader2 className="animate-spin" aria-hidden />;
  return (
    <div className="flex flex-col items-stretch gap-2 sm:items-end">
      <div className="flex flex-wrap gap-2">
        {project.source_type === "github" ? (
          <Button
            disabled={pending !== null}
            onClick={() =>
              run("sync", async () => {
                const result = await api<{ scan: ScanSummary }>(`/projects/${project.id}/sync`, {
                  method: "POST",
                  json: {},
                });
                return `/scans/${result.scan.id}`;
              })
            }
          >
            {pending === "sync" ? spinner : <RefreshCw aria-hidden />}
            Get latest and scan
          </Button>
        ) : (
          <>
            <Button disabled={pending !== null} onClick={() => picker.current?.click()}>
              {pending === "upload" ? spinner : <Upload aria-hidden />}
              Upload new version
            </Button>
            <input
              ref={picker}
              type="file"
              accept=".zip,application/zip"
              aria-label="New version as ZIP"
              className="sr-only"
              tabIndex={-1}
              onChange={(event) => {
                const file = event.target.files?.[0];
                event.target.value = "";
                if (!file) return;
                void run("upload", async () => {
                  const result = await api<{ scan: ScanSummary }>(
                    `/projects/upload?project_id=${project.id}`,
                    { method: "POST", body: file },
                  );
                  return `/scans/${result.scan.id}`;
                });
              }}
            />
          </>
        )}
        <DeleteProject
          name={project.name}
          pending={pending === "delete"}
          onConfirm={() =>
            run("delete", async () => {
              await api(`/projects/${project.id}`, { method: "DELETE" });
              return "/projects";
            })
          }
        />
      </div>
      {error ? <Notice>{error}</Notice> : null}
    </div>
  );
}

function DeleteProject({
  name,
  pending,
  onConfirm,
}: {
  name: string;
  pending: boolean;
  onConfirm: () => void;
}) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button variant="light" size="icon" aria-label="Delete project" onClick={() => setOpen(true)}>
        {pending ? <Loader2 className="animate-spin" aria-hidden /> : <Trash2 aria-hidden />}
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Delete {name}?</DialogTitle>
            <DialogDescription>
              This removes the stored copy, every scan and every fix of this project. It cannot be
              undone. Your original code is not touched.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <DialogClose className="h-11 rounded-full bg-white px-5 font-medium shadow-pill hover:bg-fill">
              Keep it
            </DialogClose>
            <Button
              variant="danger"
              onClick={() => {
                setOpen(false);
                onConfirm();
              }}
            >
              Delete project
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}
