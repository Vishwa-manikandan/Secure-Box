import Link from "next/link";
import { Sparkles } from "lucide-react";

import { PageHeader } from "@/components/page-header";
import { PlannedFeature } from "@/components/planned-feature";
import { buttonVariants } from "@/components/ui/button";
import { DataSourceBadge } from "@/components/ui/data-source-badge";

export const metadata = { title: "Skill Studio" };

export default function SkillStudioPage() {
  return (
    <div className="space-y-5">
      <PageHeader
        title="Skill Studio"
        description="Author reusable security review skills: focused instructions, evidence requirements and output contracts."
        badge={<DataSourceBadge kind="planned" />}
      />

      <PlannedFeature
        icon={Sparkles}
        title="Skill authoring is not enabled yet"
        description="The shell reserves a home for skills, but this phase does not ship an editor, execution runtime or model integration. Nothing on this page creates or runs a skill."
        points={[
          "Versioned skill definitions with explicit inputs and outputs",
          "Evidence requirements enforced before a claim is shown",
          "Prompt-injection boundaries for repository content",
          "Test harness for replaying a skill against stored scans",
        ]}
        action={
          <Link href="/security" className={buttonVariants({ variant: "outline" })}>
            Review current findings
          </Link>
        }
        note="Planned capability. No skill can be created in this phase."
      />
    </div>
  );
}
