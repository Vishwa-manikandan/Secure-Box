import { FolderGit2, LayoutGrid, ScanLine, Settings, ShieldCheck, Wrench } from "lucide-react";

export const NAV = [
  { href: "/", label: "Dashboard", icon: LayoutGrid },
  { href: "/projects", label: "Projects", icon: FolderGit2 },
  { href: "/scans", label: "Scans", icon: ScanLine },
  { href: "/fixes", label: "Fixes", icon: Wrench },
  { href: "/rules", label: "Rules", icon: ShieldCheck },
  { href: "/settings", label: "Settings", icon: Settings },
];

export function isCurrent(pathname: string, href: string): boolean {
  return href === "/" ? pathname === "/" : pathname === href || pathname.startsWith(`${href}/`);
}
