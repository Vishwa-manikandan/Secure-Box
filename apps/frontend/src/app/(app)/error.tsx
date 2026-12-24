"use client";

import { TriangleAlert } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Empty } from "@/components/ui/primitives";

export default function ErrorPage({ reset }: { error: Error; reset: () => void }) {
  return (
    <section className="card">
      <Empty
        icon={TriangleAlert}
        title="This page could not be shown"
        action={<Button onClick={reset}>Try again</Button>}
      >
        Your data is safe. If it happens again, check the server log.
      </Empty>
    </section>
  );
}
