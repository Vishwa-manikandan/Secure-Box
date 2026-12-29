import { Check } from "lucide-react";

import { Logo } from "@/components/brand";

const POINTS = [
  "Finds leaked keys, risky code and packages with known holes",
  "Suggests fixes and checks them before you use them",
  "Reads your code without ever running it",
];

export default function AuthLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="min-h-dvh md:p-3">
      <main className="grid min-h-dvh bg-frame p-4 md:min-h-[calc(100dvh-1.5rem)] md:rounded-frame md:border-2 md:border-white md:p-5 lg:grid-cols-2">
        <section className="surface-orange hidden flex-col justify-between rounded-card p-10 text-white lg:flex">
          <p className="flex items-center gap-3 text-xl font-medium tracking-tight text-ink">
            <Logo />
            Securebox
          </p>
          <div className="[text-shadow:0_1px_3px_rgba(0,0,0,.25)]">
            <p className="max-w-md text-[44px] font-light leading-[1.08] tracking-[-0.035em]">
              Know what is unsafe in your code. Then fix it.
            </p>
            <ul className="mt-8 space-y-3 text-base font-medium">
              {POINTS.map((point) => (
                <li key={point} className="flex items-center gap-3">
                  <Check className="h-5 w-5 shrink-0" aria-hidden />
                  {point}
                </li>
              ))}
            </ul>
          </div>
        </section>
        <section className="flex flex-col items-center justify-center px-2 py-10">
          <div className="w-full max-w-sm">
            <p className="mb-8 flex items-center gap-3 text-lg font-medium tracking-tight lg:hidden">
              <Logo />
              Securebox
            </p>
            {children}
          </div>
        </section>
      </main>
    </div>
  );
}
