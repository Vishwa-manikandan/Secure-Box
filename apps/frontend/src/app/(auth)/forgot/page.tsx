import { ForgotForm } from "@/components/auth/email-forms";
import { Notice } from "@/components/ui/primitives";
import type { AuthOptions } from "@/lib/api";
import { fetchApi } from "@/lib/server";

export const metadata = { title: "Forgot password" };

export default async function ForgotPage() {
  const options = await fetchApi<AuthOptions>("/auth/options");
  if (!options.data) return <Notice>{options.error}</Notice>;
  if (!options.data.email_enabled) {
    return (
      <Notice tone="amber">
        This server does not send email. Ask the person who runs it to set a new password for you.
      </Notice>
    );
  }
  return <ForgotForm />;
}
