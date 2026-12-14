import { Wrench } from "lucide-react";

import { DemoNotice } from "@/components/demo-notice";
import { PageHeader } from "@/components/page-header";
import { PlannedFeature } from "@/components/planned-feature";
import { SectionHeader } from "@/components/section-header";
import { CodeDiffViewer } from "@/components/security/code-diff-viewer";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { DataSourceBadge } from "@/components/ui/data-source-badge";
import { SAMPLE_DIFF } from "@/lib/demo-data";

export const metadata = { title: "Auto Repair" };

export default function AutoRepairPage() {
  return (
    <div className="space-y-5">
      <PageHeader
        title="Auto Repair"
        description="Proposed patches for validated findings, with the evidence and tests behind each change."
        badge={<DataSourceBadge kind="planned" />}
        actions={
          <Button disabled title="Patch generation is not implemented">
            <Wrench aria-hidden />
            Generate patch
          </Button>
        }
      />

      <DemoNotice>
        The diff below is static sample data, not a generated repair. No patch engine is connected
        and nothing can be applied from this page.
      </DemoNotice>

      <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1.65fr)_minmax(0,1fr)]">
        <section aria-labelledby="diff-heading" className="min-w-0">
          <SectionHeader
            id="diff-heading"
            title="Sample repair preview"
            description="How a proposed patch and its verification will be presented."
            action={<DataSourceBadge kind="sample" />}
          />
          <div className="mt-3">
            <CodeDiffViewer
              file={SAMPLE_DIFF.file}
              lines={SAMPLE_DIFF.lines}
              additions={SAMPLE_DIFF.additions}
              deletions={SAMPLE_DIFF.deletions}
            />
          </div>
        </section>

        <aside className="min-w-0 space-y-4">
          <Card>
            <CardContent className="p-4">
              <h2 className="text-[13px] font-semibold text-foreground">Repair workflow</h2>
              <ol className="mt-3 space-y-2.5">
                {[
                  "Match a finding to a validated rule and evidence",
                  "Generate a minimal patch for the affected lines",
                  "Run the project's tests in an isolated sandbox",
                  "Re-scan the changed files before proposing the diff",
                ].map((step, index) => (
                  <li key={step} className="flex gap-2.5 text-[11.5px] leading-5 text-muted-foreground">
                    <span className="grid h-5 w-5 shrink-0 place-items-center rounded border border-border font-mono text-[9.5px] text-muted-foreground">
                      {index + 1}
                    </span>
                    <span>{step}</span>
                  </li>
                ))}
              </ol>
              <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-border pt-3">
                <Button disabled size="sm" variant="outline">
                  Apply fix
                </Button>
                <span className="text-[10px] text-muted-foreground">
                  Disabled until repair exists
                </span>
              </div>
            </CardContent>
          </Card>

          <PlannedFeature
            icon={Wrench}
            title="Repair engine not enabled"
            description="Auto Repair will only surface patches that pass deterministic validation."
            points={[
              "Bounded patches scoped to the finding",
              "No execution of untrusted repository code",
              "Test results shown with every proposal",
            ]}
            note="This page is a layout preview; it does not write to any file."
          />
        </aside>
      </div>
    </div>
  );
}
