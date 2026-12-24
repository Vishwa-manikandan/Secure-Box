import { cn } from "@/lib/utils";

export function Logo({ className }: { className?: string }) {
  return (
    <span
      className={cn("grid h-12 w-12 place-items-center rounded-[16px] bg-ink", className)}
      aria-hidden
    >
      <svg viewBox="0 0 24 24" className="h-6 w-6">
        <path d="M12 2l8 3.300v6.200c0 5-3.300 8.600-8 10.500-4.700-1.900-8-5.500-8-10.500V5.300L12 2z" fill="#fff" />
        <rect x="10.600" y="7" width="2.800" height="9.500" rx="1.400" fill="#111214" />
      </svg>
    </span>
  );
}
