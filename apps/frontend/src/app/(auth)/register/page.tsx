import { AuthForm } from "@/components/auth/auth-form";
import { Notice } from "@/components/ui/primitives";
import type { AuthOptions } from "@/lib/api";
import { fetchApi } from "@/lib/server";

export const metadata = { title: "Create account" };

export default async function RegisterPage({
  searchParams,
}: {
  searchParams: Promise<{ next?: string }>;
}) {
  const { next } = await searchParams;
  const options = await fetchApi<AuthOptions>("/auth/options");
  if (!options.data) return <Notice>{options.error}</Notice>;
  if (!options.data.registration_enabled) {
    return <Notice tone="amber">New accounts are closed on this server.</Notice>;
  }
  return (
    <AuthForm
      mode="register"
      next={next}
      minLength={options.data.password_min_length}
      canRegister={options.data.registration_enabled}
      sheetNotice={options.data.accounts_in_google_sheet}
    />
  );
}
