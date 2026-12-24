import {
  DeleteAccount,
  GitHubForm,
  PasswordForm,
  ProfileForm,
} from "@/components/settings/settings-forms";
import { PageTitle, Unavailable } from "@/components/ui/primitives";
import type { AuthOptions, GitHubConnection, User } from "@/lib/api";
import { fetchApi } from "@/lib/server";

export const metadata = { title: "Settings" };

export default async function SettingsPage() {
  const [user, github, options] = await Promise.all([
    fetchApi<User>("/auth/me"),
    fetchApi<GitHubConnection>("/github/connection"),
    fetchApi<AuthOptions>("/auth/options"),
  ]);
  if (!user.data || !github.data || !options.data) {
    return <Unavailable message={user.error ?? github.error ?? options.error ?? ""} />;
  }
  return (
    <>
      <PageTitle title="Settings" />
      <div className="grid grid-cols-1 items-start gap-3 lg:grid-cols-2">
        <ProfileForm user={user.data} />
        <GitHubForm initial={github.data} />
        <PasswordForm minLength={options.data.password_min_length} />
        <DeleteAccount />
      </div>
    </>
  );
}
