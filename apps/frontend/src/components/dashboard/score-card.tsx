import Link from "next/link";
import { ArrowUpRight } from "lucide-react";

import { cn } from "@/lib/utils";

const GLYPHS: Record<string, string[]> = {
  "0": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
  "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
  "2": ["11110", "00001", "00001", "01110", "10000", "10000", "11111"],
  "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
  "4": ["10010", "10010", "10010", "11111", "00010", "00010", "00010"],
  "5": ["11111", "10000", "10000", "11110", "00001", "00001", "11110"],
  "6": ["01110", "10000", "10000", "11110", "10001", "10001", "01110"],
  "7": ["11111", "00001", "00010", "00010", "00100", "00100", "00100"],
  "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
  "9": ["01110", "10001", "10001", "01111", "00001", "00001", "01110"],
  "–": ["00000", "00000", "00000", "11111", "00000", "00000", "00000"],
  "+": ["00000", "00100", "00100", "11111", "00100", "00100", "00000"],
};

function DotNumber({ text }: { text: string }) {
  const characters = [...text];
  return (
    <svg
      viewBox={`0 0 ${characters.length * 6 - 1} 7`}
      className="h-[72px] max-w-full sm:h-[84px]"
      fill="currentColor"
      aria-hidden
    >
      {characters.flatMap((character, index) =>
        (GLYPHS[character] ?? []).flatMap((row, y) =>
          [...row].map((cell, x) =>
            cell === "1" ? (
              <rect
                key={`${index}-${x}-${y}`}
                x={index * 6 + x + 0.06}
                y={y + 0.06}
                width={0.88}
                height={0.88}
                rx={0.16}
              />
            ) : null,
          ),
        ),
      )}
    </svg>
  );
}

const TICKS = 41;

export function ScoreCard({
  title,
  value,
  status,
  note,
  gauge,
  href,
  linkLabel,
  surface,
}: {
  title: string;
  value: number | null;
  status: string;
  note: string;
  /** Position of the marker, 0 to 100. */
  gauge: number | null;
  href: string;
  linkLabel: string;
  surface: "green" | "orange" | "slate";
}) {
  const text = value === null ? "–" : value > 999 ? "999+" : String(value);
  const marker = gauge === null ? -1 : Math.round((gauge / 100) * (TICKS - 1));
  return (
    <section
      aria-label={title}
      className={cn(
        "flex min-h-[210px] flex-col rounded-card p-4 text-white shadow-card sm:p-5",
        { green: "surface-green", orange: "surface-orange", slate: "surface-slate" }[surface],
      )}
    >
      <div className="flex items-center justify-between gap-2">
        <h2 className="truncate rounded-full bg-white/85 px-2.5 py-1.5 text-[11px] tracking-tight sm:px-3 sm:text-xs sm:tracking-normal font-medium text-ink">
          {title}
        </h2>
        <Link
          href={href}
          aria-label={linkLabel}
          className="grid h-8 w-8 shrink-0 place-items-center rounded-full bg-white/85 text-ink hover:bg-white"
        >
          <ArrowUpRight className="h-4 w-4" aria-hidden />
        </Link>
      </div>
      <div className="flex flex-1 flex-col items-center justify-center gap-3 py-4">
        <DotNumber text={text} />
        <p className="flex flex-wrap items-center justify-center gap-2 text-center text-[13px] font-medium">
          <span className="sr-only">{value === null ? "No value yet" : value}</span>
          <span className="rounded-full bg-white px-3 py-1 text-xs text-ink">{status}</span>
          <span className="[text-shadow:0_1px_2px_rgba(0,0,0,.28)]">{note}</span>
        </p>
      </div>
      <div className="flex h-5 items-end justify-between" aria-hidden>
        {Array.from({ length: TICKS }, (_, index) => (
          <span
            key={index}
            className={cn(
              "w-[1.5px] rounded-full bg-white",
              index === marker ? "h-5" : index % 5 === 0 ? "h-2.5 opacity-70" : "h-1.5 opacity-50",
              index % 2 === 1 && index !== marker && "hidden sm:block",
            )}
          />
        ))}
      </div>
    </section>
  );
}
