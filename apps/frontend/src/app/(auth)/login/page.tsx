import { AuthForm } from "@/components/auth/auth-form";
import { Notice } from "@/components/ui/primitives";
import type { AuthOptions } from "@/lib/api";
import { fetchApi } from "@/lib/server";

export const metadata = { title: "Sign in" };

export default async function LoginPage({
  searchParams,
}: {
  searchParams: Promise<{ next?: string }>;
}) {
  const { next } = await searchParams;
  const options = await fetchApi<AuthOptions>("/auth/options");
  if (!options.data) return <Notice>{options.error}</Notice>;
  return (
    <AuthForm
      mode="login"
      next={next}
      minLength={options.data.password_min_length}
      canRegister={options.data.registration_enabled}
      canReset={options.data.email_enabled}
    />
  );
}
