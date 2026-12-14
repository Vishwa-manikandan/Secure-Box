import Link from "next/link";
import { LibraryBig } from "lucide-react";

import { PageHeader } from "@/components/page-header";
import { PlannedFeature } from "@/components/planned-feature";
import { buttonVariants } from "@/components/ui/button";
import { DataSourceBadge } from "@/components/ui/data-source-badge";

export const metadata = { title: "Skill Library" };

export default function SkillLibraryPage() {
  return (
    <div className="space-y-5">
      <PageHeader
        title="Skill Library"
        description="Installed review skills, their versions and the scans they have been evaluated against."
        badge={<DataSourceBadge kind="planned" />}
      />

      <PlannedFeature
        icon={LibraryBig}
        title="The skill library is empty"
        description="No skills are installed because skill execution is not part of this phase. The catalog below will list versioned, reviewable skills once that runtime exists."
        points={[
          "Built-in and workspace-authored skills",
          "Version pinning with change history",
          "Evaluation results tied to stored scans",
          "Explicit permissions per skill",
        ]}
        action={
          <Link href="/rules" className={buttonVariants({ variant: "outline" })}>
            Browse deterministic rules
          </Link>
        }
        note="Planned capability. The deterministic rule catalog is available today."
      />
    </div>
  );
}
