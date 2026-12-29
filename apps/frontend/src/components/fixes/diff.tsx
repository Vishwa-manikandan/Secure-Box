import { cn } from "@/lib/utils";

export function Diff({ patch }: { patch: string }) {
  const lines = patch.replace(/\n$/, "").split("\n");
  return (
    <div className="overflow-x-auto rounded-[20px] bg-ink py-3 font-mono text-xs leading-6 text-white/80">
      <pre className="w-max min-w-full">
        {lines.map((line, index) => {
          const header = /^(---|\+\+\+|@@|\\)/.test(line);
          return (
            <span
              key={index}
              className={cn(
                "block px-4",
                header && "text-white/45",
                !header && line.startsWith("+") && "bg-emerald-400/20 text-emerald-200",
                !header && line.startsWith("-") && "bg-red-400/20 text-red-200",
              )}
            >
              {line || " "}
            </span>
          );
        })}
      </pre>
    </div>
  );
}
