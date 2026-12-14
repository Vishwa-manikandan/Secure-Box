import Link from "next/link";
import { Compass } from "lucide-react";

import { buttonVariants } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";

export default function NotFound() {
  return (
    <div className="mx-auto max-w-xl py-10">
      <div className="rounded-lg border border-border bg-surface">
        <EmptyState
          icon={Compass}
          title="Page not found"
          description="This route does not exist. The scan may have been deleted, or the link may be out of date."
          action={
            <>
              <Link href="/" className={buttonVariants()}>
                Back to dashboard
              </Link>
              <Link href="/scans" className={buttonVariants({ variant: "outline" })}>
                Scan history
              </Link>
            </>
          }
        />
      </div>
    </div>
  );
}
