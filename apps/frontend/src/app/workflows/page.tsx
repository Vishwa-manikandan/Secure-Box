import { Workflow } from "lucide-react";

import { DemoNotice } from "@/components/demo-notice";
import { PageHeader } from "@/components/page-header";
import { PlannedFeature } from "@/components/planned-feature";
import { SectionHeader } from "@/components/section-header";
import { ScanProgress } from "@/components/security/scan-progress";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { DataSourceBadge } from "@/components/ui/data-source-badge";
import { DEMO_WORKFLOW } from "@/lib/demo-data";
import { cn } from "@/lib/utils";

export const metadata = { title: "Workflows" };

const STEP_STYLE: Record<string, string> = {
  complete: "border-primary/30 bg-primary/[0.08] text-primary",
  active: "border-border bg-white/[0.06] text-foreground",
  pending: "border-border bg-transparent text-muted-foreground",
};

export default function WorkflowsPage() {
  return (
    <div className="space-y-5">
      <PageHeader
        title="Workflows"
        description="Scheduled and event-driven scan pipelines with explicit stages, retries and exports."
        badge={<DataSourceBadge kind="planned" />}
        actions={
          <Button disabled title="The workflow engine is not implemented">
            <Workflow aria-hidden />
            New workflow
          </Button>
        }
      />

      <DemoNotice>
        This is a static sample run. No workflow engine is connected, nothing is scheduled and no
        files are being analyzed by the interface below.
      </DemoNotice>

      <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1.65fr)_minmax(0,1fr)]">
        <section aria-labelledby="sample-run-heading" className="min-w-0">
          <SectionHeader
            id="sample-run-heading"
            title="Sample run"
            description="Illustrates how pipeline progress will be reported."
            action={<DataSourceBadge kind="sample" />}
          />

          <Card className="mt-3">
            <CardContent className="p-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2">
                    <h3 className="text-[13px] font-semibold text-foreground">
                      {DEMO_WORKFLOW.name}
                    </h3>
                    <Badge variant="sample">Sample</Badge>
                  </div>
                  <p className="mt-1 text-[11.5px] leading-5 text-muted-foreground">
                    {DEMO_WORKFLOW.description}
                  </p>
                </div>
                <span className="rounded border border-border px-1.5 py-0.5 font-mono text-[10px] text-muted-foreground">
                  Not scheduled
                </span>
              </div>

              <ol className="mt-4 flex flex-wrap items-center gap-1.5" aria-label="Workflow stages">
                {DEMO_WORKFLOW.steps.map((step, index) => (
                  <li key={step.label} className="flex items-center gap-1.5">
                    <span
                      className={cn(
                        "inline-flex h-6 items-center rounded border px-2 text-[10.5px] font-medium",
                        STEP_STYLE[step.state],
                      )}
                      aria-current={step.state === "active" ? "step" : undefined}
                    >
                      {step.label}
                    </span>
                    {index < DEMO_WORKFLOW.steps.length - 1 ? (
                      <span aria-hidden className="h-px w-3 bg-border" />
                    ) : null}
                  </li>
                ))}
              </ol>

              <div className="mt-4 border-t border-border pt-4">
                <ScanProgress
                  label={`Stage: ${DEMO_WORKFLOW.stage}`}
                  value={DEMO_WORKFLOW.progress}
                  detail={DEMO_WORKFLOW.detail}
                />
              </div>

              <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-border pt-3">
                <Button disabled size="sm" variant="outline">
                  Run workflow
                </Button>
                <Button disabled size="sm" variant="ghost">
                  Edit
                </Button>
                <span className="text-[10px] text-muted-foreground">
                  Disabled — sample run only
                </span>
              </div>
            </CardContent>
          </Card>
        </section>

        <aside className="min-w-0">
          <PlannedFeature
            icon={Workflow}
            title="Workflow engine not enabled"
            description="Scanning today runs on demand from Scan History. Automation arrives later, with the same deterministic scanner underneath."
            points={[
              "Scheduled scans for allowed local paths",
              "Stage-level retries with visible state",
              "SARIF and JSON export on completion",
              "Failure notifications without fake success",
            ]}
            note="No workflow is stored or executed in this phase."
          />
        </aside>
      </div>
    </div>
  );
}
