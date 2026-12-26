import Link from "next/link";

import { buttonVariants } from "@/components/ui/button";

/** Read a page number from the address. */
export function pageNumber(value: string | undefined): number {
  return Math.min(1_000_000, Math.max(1, Number.parseInt(value ?? "1", 10) || 1));
}

export function Pager({
  page,
  size,
  total,
  path,
  query,
}: {
  page: number;
  size: number;
  total: number;
  path: string;
  query?: string;
}) {
  const pages = Math.max(1, Math.ceil(total / size));
  if (pages === 1) return null;
  const href = (target: number) =>
    `${path}?${new URLSearchParams({ ...(query ? { q: query } : {}), page: String(target) })}`;
  const link = buttonVariants({ variant: "light", size: "sm" });
  return (
    <nav aria-label="Pages" className="mt-4 grid grid-cols-[1fr_auto_1fr] items-center gap-3">
      <span className="text-right">
        {page > 1 ? (
          <Link className={link} href={href(Math.min(page - 1, pages))}>Newer</Link>
        ) : null}
      </span>
      <span className="text-muted">
        {page} of {pages}
      </span>
      <span>
        {page < pages ? <Link className={link} href={href(page + 1)}>Older</Link> : null}
      </span>
    </nav>
  );
}
