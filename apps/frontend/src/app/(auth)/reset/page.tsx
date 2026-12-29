import { ResetForm } from "@/components/auth/email-forms";
import { Notice } from "@/components/ui/primitives";
import type { AuthOptions } from "@/lib/api";
import { fetchApi } from "@/lib/server";

export const metadata = { title: "New password" };

export default async function ResetPage() {
  const options = await fetchApi<AuthOptions>("/auth/options");
  if (!options.data) return <Notice>{options.error}</Notice>;
  return <ResetForm minLength={options.data.password_min_length} />;
}
