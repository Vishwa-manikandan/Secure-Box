import {
  Code2,
  FolderGit2,
  History,
  LayoutDashboard,
  Library,
  Settings,
  ShieldCheck,
  Sparkles,
  Workflow,
  Wrench,
  type LucideIcon,
} from "lucide-react";

export interface NavItem {
  href: string;
  label: string;
  description: string;
  icon: LucideIcon;
  match: string[];
}

export interface NavGroup {
  label: string;
  items: NavItem[];
}

export const NAV_GROUPS: NavGroup[] = [
  {
    label: "Overview",
    items: [
      {
        href: "/",
        label: "Dashboard",
        description: "Posture, recent scans and activity",
        icon: LayoutDashboard,
        match: ["/"],
      },
      {
        href: "/repositories",
        label: "Repositories",
        description: "Connected repositories and scan targets",
        icon: FolderGit2,
        match: ["/repositories"],
      },
    ],
  },
  {
    label: "Security",
    items: [
      {
        href: "/security",
        label: "Security Center",
        description: "Findings from the latest scan",
        icon: ShieldCheck,
        match: ["/security"],
      },
      {
        href: "/code-review",
        label: "Code Review",
        description: "AI-assisted review workspace",
        icon: Code2,
        match: ["/code-review"],
      },
      {
        href: "/auto-repair",
        label: "Auto Repair",
        description: "Review and verify proposed fixes",
        icon: Wrench,
        match: ["/auto-repair"],
      },
    ],
  },
  {
    label: "Intelligence",
    items: [
      {
        href: "/skill-studio",
        label: "Skill Studio",
        description: "Create and inspect agent skills",
        icon: Sparkles,
        match: ["/skill-studio"],
      },
      {
        href: "/skill-library",
        label: "Skill Library",
        description: "Browse validated skills",
        icon: Library,
        match: ["/skill-library"],
      },
    ],
  },
  {
    label: "Operations",
    items: [
      {
        href: "/workflows",
        label: "Workflows",
        description: "Automated scan and review pipelines",
        icon: Workflow,
        match: ["/workflows"],
      },
      {
        href: "/scans",
        label: "Scan History",
        description: "Every scan, coverage report and SARIF export",
        icon: History,
        match: ["/scans"],
      },
    ],
  },
];

export const SETTINGS_ITEM: NavItem = {
  href: "/settings",
  label: "Settings",
  description: "Workspace, preferences and shortcuts",
  icon: Settings,
  match: ["/settings"],
};

export const ALL_NAV_ITEMS: NavItem[] = [
  ...NAV_GROUPS.flatMap((group) => group.items),
  SETTINGS_ITEM,
];

export function findActiveItem(pathname: string): NavItem | undefined {
  return ALL_NAV_ITEMS.find((item) =>
    item.match.some((prefix) => (prefix === "/" ? pathname === "/" : pathname.startsWith(prefix))),
  );
}

export function breadcrumbFor(pathname: string): { parent?: NavItem; current: string } {
  const active = findActiveItem(pathname);
  if (pathname.startsWith("/scans/") && pathname !== "/scans") {
    return { parent: ALL_NAV_ITEMS.find((item) => item.href === "/scans"), current: "Scan detail" };
  }
  if (pathname === "/rules") {
    return { parent: ALL_NAV_ITEMS.find((item) => item.href === "/security"), current: "Rule catalog" };
  }
  return { current: active?.label ?? "Securebox" };
}
