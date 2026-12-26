"use client";

import { useId, useState, type CSSProperties } from "react";
import Link from "next/link";
import { ArrowRight, ChevronDown, ChevronUp } from "lucide-react";

import { Time } from "@/components/ui/time";
import { FINISH_CLASS, finishOf } from "@/components/wallet/finish";
import { plural, type OverviewProject } from "@/lib/api";
import { cn } from "@/lib/utils";

const CLOSED_POCKET =
  "M3 32 Q3 3 32 3 H112 C158 3 164 36 220 36 C276 36 282 3 328 3 H408 Q437 3 437 32 V204 Q437 233 408 233 H32 Q3 233 3 204 Z";
/** The same pocket with a notch for the tab. */
const POCKET =
  "M3 32 Q3 3 32 3 H112 C158 3 164 36 220 36 C276 36 282 3 328 3 H408 Q437 3 437 32 V204 Q437 233 408 233 H276 Q266 233 264 222 L262 212 Q260 200 248 200 H192 Q180 200 178 212 L176 222 Q174 233 164 233 H32 Q3 233 3 204 Z";

/** The projects as cards in a pocket that shows how many findings are open. */
export function Wallet({
  projects,
  projectsTotal,
  openTotal,
}: {
  projects: OverviewProject[];
  projectsTotal: number;
  /** Null until a scan has finished. */
  openTotal: number | null;
}) {
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [open, setOpen] = useState(false);
  const gradient = useId();

  const selected = projects.find((project) => project.id === selectedId);
  const total = selected ? selected.findings_count : openTotal;
  const value = projects.length === 0 ? "0" : (total?.toLocaleString("en") ?? "–");
  const isRaised = (project: OverviewProject) => open || project.id === selected?.id;

  return (
    <section aria-label="Projects" className="wallet-frame">
      <div
        className="wallet"
        style={
          {
            "--rows": projects.length,
            "--raised": projects.filter(isRaised).length,
          } as CSSProperties
        }
      >
        {projects.map((project, row) => (
          <button
            key={project.id}
            type="button"
            className={cn("wallet-card", FINISH_CLASS[finishOf(project)])}
            style={
              {
                "--row": row,
                "--above": projects.slice(0, row).filter(isRaised).length,
              } as CSSProperties
            }
            data-raised={isRaised(project)}
            aria-pressed={project.id === selected?.id}
            onClick={() => setSelectedId(project.id === selected?.id ? null : project.id)}
          >
            <span className="wallet-card-top">
              <span className="truncate">{project.name}</span>
              <span className="tabular-nums">
                {project.findings_count?.toLocaleString("en") ?? <span aria-hidden>–</span>}
                {project.findings_count === null ? null : (
                  <span className="sr-only">
                    {project.findings_count === 1 ? " open finding" : " open findings"}
                  </span>
                )}
              </span>
            </span>
            <span className="wallet-card-more">
              <span>
                {project.last_scan_at ? (
                  <>
                    Scanned <Time value={project.last_scan_at} style="relative" />
                  </>
                ) : (
                  "No finished scan yet"
                )}
              </span>
              {project.score === null ? null : <span>Score {project.score}</span>}
            </span>
          </button>
        ))}

        <div className="wallet-pocket">
          <svg viewBox="0 0 440 236" aria-hidden>
            <defs>
              <linearGradient id={gradient} x1="0" y1="0" x2="0" y2="1">
                <stop offset="0" stopColor="#ffffff" />
                <stop offset="1" stopColor="#e4e4e8" />
              </linearGradient>
            </defs>
            <path d={projects.length > 0 ? POCKET : CLOSED_POCKET} fill={`url(#${gradient})`} stroke="#c4c5cb" strokeWidth="6" />
          </svg>
          <div className="wallet-total" aria-live="polite">
            <p className="wallet-value" data-long={value.length > 5}>{value}</p>
            <p className="wallet-label">
              {projects.length === 0
                ? "Your projects will sit here as cards"
                : selected
                  ? `Open in ${selected.name}`
                  : total === 1
                    ? "Open finding"
                    : "Open findings"}
            </p>
          </div>
          {projects.length > 0 ? (
            <Link href={selected ? `/projects/${selected.id}` : "/projects"} className="wallet-link">
              {selected
                ? "Open project"
                : projectsTotal > projects.length
                  ? `All ${plural(projectsTotal, "project")}`
                  : "All projects"}
              <ArrowRight className="h-4 w-4" aria-hidden />
            </Link>
          ) : null}
          {projects.length > 0 ? (
            <button
              type="button"
              className="wallet-tab"
              aria-expanded={open}
              aria-label={open ? "Tuck cards in" : "Pull cards out"}
              title={open ? "Tuck cards in" : "Pull cards out"}
              onClick={() => setOpen(!open)}
            >
              {open ? (
                <ChevronDown className="h-4 w-4" aria-hidden />
              ) : (
                <ChevronUp className="h-4 w-4" aria-hidden />
              )}
            </button>
          ) : null}
        </div>
      </div>
    </section>
  );
}
