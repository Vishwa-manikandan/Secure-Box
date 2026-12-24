"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Notice } from "@/components/ui/primitives";
import type { GitHubConnection, User } from "@/lib/api";
import { api, markSessionFresh, messageOf } from "@/lib/client";

function useSubmit() {
  const [pending, setPending] = useState(false);
  const [result, setResult] = useState<{ tone: "red" | "green"; text: string } | null>(null);
  async function submit(action: () => Promise<string>): Promise<boolean> {
    setPending(true);
    setResult(null);
    try {
      setResult({ tone: "green", text: await action() });
      return true;
    } catch (reason) {
      setResult({ tone: "red", text: messageOf(reason) });
      return false;
    } finally {
      setPending(false);
    }
  }
  return {
    pending,
    submit,
    notice: result ? <Notice tone={result.tone}>{result.text}</Notice> : null,
  };
}

function Section({
  title,
  note,
  children,
}: {
  title: string;
  note: string;
  children: React.ReactNode;
}) {
  return (
    <section className="card p-5 sm:p-6">
      <h2 className="text-lg font-medium tracking-tight">{title}</h2>
      <p className="mb-5 mt-0.5 leading-6 text-muted">{note}</p>
      {children}
    </section>
  );
}

export function ProfileForm({ user }: { user: User }) {
  const router = useRouter();
  const [name, setName] = useState(user.display_name ?? "");
  const form = useSubmit();
  return (
    <Section title="Profile" note={`Signed in as ${user.email}`}>
      <form
        className="space-y-4"
        onSubmit={(event) => {
          event.preventDefault();
          void form.submit(async () => {
            await api("/auth/me", { method: "PATCH", json: { display_name: name } });
            router.refresh();
            return "Saved.";
          });
        }}
      >
        <div>
          <label htmlFor="name" className="label">Name</label>
          <input id="name" className="field" required maxLength={120} autoComplete="name" value={name} onChange={(event) => setName(event.target.value)} />
        </div>
        {form.notice}
        <Button type="submit" disabled={form.pending || !name.trim()}>Save</Button>
      </form>
    </Section>
  );
}

export function PasswordForm({ minLength }: { minLength: number }) {
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const form = useSubmit();
  return (
    <Section title="Password" note="Changing it signs you out on your other devices.">
      <form
        className="space-y-4"
        onSubmit={async (event) => {
          event.preventDefault();
          const saved = await form.submit(async () => {
            await api("/auth/password", {
              method: "POST",
              json: { current_password: current, new_password: next },
            });
            markSessionFresh();
            return "Password changed.";
          });
          if (saved) {
            setCurrent("");
            setNext("");
          }
        }}
      >
        <div>
          <label htmlFor="current-password" className="label">Current password</label>
          <input id="current-password" type="password" className="field" required autoComplete="current-password" value={current} onChange={(event) => setCurrent(event.target.value)} />
        </div>
        <div>
          <label htmlFor="new-password" className="label">New password</label>
          <input id="new-password" type="password" className="field" required minLength={minLength} autoComplete="new-password" aria-describedby="new-password-hint" value={next} onChange={(event) => setNext(event.target.value)} />
          <p id="new-password-hint" className="mt-1.5 text-xs text-muted">At least {minLength} characters</p>
        </div>
        {form.notice}
        <Button type="submit" disabled={form.pending}>Change password</Button>
      </form>
    </Section>
  );
}

export function GitHubForm({ initial }: { initial: GitHubConnection }) {
  const [connection, setConnection] = useState(initial);
  const [token, setToken] = useState("");
  const form = useSubmit();
  if (!connection.available) {
    return (
      <Section title="GitHub" note="Public repositories work without a connection.">
        <p className="leading-6">
          Private repositories are not set up on this server. You can upload them as a ZIP.
        </p>
      </Section>
    );
  }
  return (
    <Section
      title="GitHub"
      note="Only needed for private repositories. The token is stored encrypted and never shown again."
    >
      {connection.connected ? (
        <div className="space-y-4">
          <p>
            Connected as <span className="font-medium">{connection.login}</span>
          </p>
          {form.notice}
          <Button
            variant="light"
            disabled={form.pending}
            onClick={() =>
              void form.submit(async () => {
                await api("/github/connection", { method: "DELETE" });
                setConnection({ ...connection, connected: false, login: null });
                return "Disconnected.";
              })
            }
          >
            Disconnect
          </Button>
        </div>
      ) : (
        <form
          className="space-y-4"
          onSubmit={(event) => {
            event.preventDefault();
            void form.submit(async () => {
              const result = await api<GitHubConnection>("/github/connection", {
                method: "PUT",
                json: { token },
              });
              setConnection(result);
              setToken("");
              return "Connected.";
            });
          }}
        >
          <div>
            <label htmlFor="github-token" className="label">Access token</label>
            <input id="github-token" type="password" className="field font-mono" required minLength={10} autoComplete="off" value={token} onChange={(event) => setToken(event.target.value)} />
            <p className="mt-1.5 text-xs leading-5 text-muted">
              Create a{" "}
              <a href="https://github.com/settings/personal-access-tokens/new" target="_blank" rel="noreferrer" className="underline underline-offset-2">
                fine-grained token
              </a>{" "}
              with read-only access to Contents.
            </p>
          </div>
          {form.notice}
          <Button type="submit" disabled={form.pending}>Connect</Button>
        </form>
      )}
    </Section>
  );
}

export function DeleteAccount() {
  const [password, setPassword] = useState("");
  const form = useSubmit();
  return (
    <Section
      title="Delete account"
      note="Removes your account, stored code, scans and fixes for good."
    >
      <form
        className="space-y-4"
        onSubmit={(event) => {
          event.preventDefault();
          void form.submit(async () => {
            await api("/auth/me", { method: "DELETE", json: { password } });
            window.location.assign("/login");
            return "Deleted.";
          });
        }}
      >
        <div>
          <label htmlFor="delete-password" className="label">Your password</label>
          <input id="delete-password" type="password" className="field" required autoComplete="current-password" value={password} onChange={(event) => setPassword(event.target.value)} />
        </div>
        {form.notice}
        <Button type="submit" variant="danger" disabled={form.pending || !password}>
          Delete my account
        </Button>
      </form>
    </Section>
  );
}
