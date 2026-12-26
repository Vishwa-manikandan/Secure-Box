import { cn } from "@/lib/utils";

/** The wallet, closed. Keep in step with app/icon.svg. */
export function Logo({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" className={cn("h-12 w-12", className)} aria-hidden>
      <path d="M2 9q0-6 6-6h16q6 0 6 6v8H2z" fill="#ec5a1d" />
      <path d="M2 13q0-6 6-6h16q6 0 6 6v8H2z" fill="#231fd8" />
      <path d="M2 17q0-5 5-5h2c3 0 3 4 7 4s4-4 7-4h2q5 0 5 5v7q0 5-5 5H7q-5 0-5-5z" fill="#111214" />
    </svg>
  );
}
