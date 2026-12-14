"use client";

import { Suspense, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { ScanLine } from "lucide-react";

import { ScanForm } from "@/components/scan-form";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";

function AutoOpen({ onOpen }: { onOpen: () => void }) {
  const searchParams = useSearchParams();
  const router = useRouter();

  useEffect(() => {
    if (searchParams.get("new") === "1") {
      onOpen();
      router.replace("/scans", { scroll: false });
    }
  }, [onOpen, router, searchParams]);

  return null;
}

export function ScanDialog() {
  const [open, setOpen] = useState(false);

  return (
    <>
      <Suspense fallback={null}>
        <AutoOpen onOpen={() => setOpen(true)} />
      </Suspense>
      <Button onClick={() => setOpen(true)}>
        <ScanLine aria-hidden />
        New scan
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Start a scan</DialogTitle>
            <DialogDescription>
              Scan a file or directory inside the server&apos;s configured roots. Repository code
              is read and analyzed; it is never executed.
            </DialogDescription>
          </DialogHeader>
          <div className="mt-4">
            <ScanForm />
          </div>
        </DialogContent>
      </Dialog>
    </>
  );
}
