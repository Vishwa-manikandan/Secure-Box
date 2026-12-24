import Link from "next/link";
import { Compass } from "lucide-react";

import { buttonVariants } from "@/components/ui/button";
import { Empty } from "@/components/ui/primitives";

export default function NotFound() {
  return (
    <div className="mx-auto max-w-xl px-4 py-16">
      <section className="card">
        <Empty
          icon={Compass}
          title="Page not found"
          action={
            <Link href="/" className={buttonVariants()}>
              Back to dashboard
            </Link>
          }
        >
          It may have been deleted, or it belongs to another account.
        </Empty>
      </section>
    </div>
  );
}
