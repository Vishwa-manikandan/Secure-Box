import { ServerOff } from "lucide-react";

export function ApiUnavailable({ message }: { message: string }) {
  return (
    <div className="flex gap-3 rounded-lg border border-amber-500/25 bg-amber-500/[0.05] p-4">
      <ServerOff className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" aria-hidden />
      <div className="min-w-0">
        <p className="text-[12.5px] font-medium text-amber-200">The API is not reachable</p>
        <p className="mt-1 text-[11.5px] leading-5 text-muted-foreground">{message}</p>
        <p className="mt-1.5 text-[10.5px] text-muted-foreground">
          Start it with{" "}
          <code className="rounded bg-black/30 px-1 py-0.5 font-mono text-[10px]">
            uvicorn app.main:app --port 8000
          </code>{" "}
          from <code className="font-mono text-[10px]">apps/backend</code>.
        </p>
      </div>
    </div>
  );
}
