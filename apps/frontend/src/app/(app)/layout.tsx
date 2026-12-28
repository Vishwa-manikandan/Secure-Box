import Link from "next/link";

import { ConfirmEmail } from "@/components/auth/confirm-email";
import { Logo } from "@/components/brand";
import { BottomBar, RailLinks } from "@/components/shell/nav-links";
import { SessionKeeper } from "@/components/shell/session-keeper";
import { UserMenu } from "@/components/shell/user-menu";
import { Unavailable } from "@/components/ui/primitives";
import type { AuthOptions, User } from "@/lib/api";
import { fetchApi } from "@/lib/server";

export const dynamic = "force-dynamic";

export default async function AppLayout({ children }: { children: React.ReactNode }) {
  const user = await fetchApi<User>("/auth/me");
  const name = user.data?.display_name ?? user.data?.email ?? "You";
  const email = user.data?.email ?? "";
  const unconfirmed =
    user.data !== null &&
    user.data.email_verified_at === null &&
    (await fetchApi<AuthOptions>("/auth/options")).data?.email_enabled === true;
  return (
    <div className="min-h-dvh md:p-3">
      <a
        href="#content"
        className="sr-only z-50 rounded-full bg-ink px-4 py-2 text-white focus:not-sr-only focus:fixed focus:left-4 focus:top-4"
      >
        Skip to content
      </a>
      <div className="min-h-dvh bg-frame md:flex md:min-h-[calc(100dvh-1.5rem)] md:rounded-frame md:border-2 md:border-white">
        <aside className="sticky top-3 hidden h-[calc(100dvh-1.750rem)] w-[88px] shrink-0 flex-col items-center gap-8 py-5 md:flex">
          <Link href="/" aria-label="Securebox home" className="rounded-[16px]">
            <Logo />
          </Link>
          <RailLinks />
          <UserMenu name={name} email={email} className="mt-auto" />
        </aside>
        <main
          id="content"
          className="mx-auto w-full min-w-0 max-w-[1480px] px-4 pb-28 pt-5 md:pb-6 md:pl-1 md:pr-5"
        >
          <div className="mb-4 flex items-center justify-between md:hidden">
            <Link href="/" className="flex items-center gap-2.5 text-base font-medium">
              <Logo className="h-10 w-10 rounded-[13px]" />
              Securebox
            </Link>
            <UserMenu name={name} email={email} className="h-10 w-10 rounded-full" />
          </div>
          {unconfirmed ? <ConfirmEmail email={email} /> : null}
          {user.data ? children : <Unavailable message={user.error} />}
        </main>
      </div>
      <BottomBar />
      <SessionKeeper />
    </div>
  );
}
