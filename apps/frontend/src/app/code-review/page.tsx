import Link from "next/link";
import { MessagesSquare } from "lucide-react";

import { PageHeader } from "@/components/page-header";
import { PlannedFeature } from "@/components/planned-feature";
import { buttonVariants } from "@/components/ui/button";
import { DataSourceBadge } from "@/components/ui/data-source-badge";

export const metadata = { title: "Code Review" };

export default function CodeReviewPage() {
  return (
    <div className="space-y-5">
      <PageHeader
        title="Code Review"
        description="Evidence-backed review comments on changed lines, grounded in deterministic scanner output."
        badge={<DataSourceBadge kind="planned" />}
      />

      <PlannedFeature
        icon={MessagesSquare}
        title="AI code review is not enabled yet"
        description="This phase ships the design system, application shell and the real deterministic scanner. Model-backed review arrives in a later phase and is intentionally not simulated here."
        points={[
          "Review comments citing exact file, line and rule evidence",
          "Prompt-injection isolation for untrusted repository content",
          "Validation of every model claim before it reaches the UI",
          "Review history linked to the scan that produced it",
        ]}
        action={
          <Link href="/security" className={buttonVariants({ variant: "outline" })}>
            Inspect current findings
          </Link>
        }
        note="No model is called on this page. Existing scan results remain available in Security Center."
      />
    </div>
  );
}
