"use client";

import Link from "next/link";
import { useState } from "react";
import { Loader2 } from "lucide-react";

import { PasswordField } from "@/components/auth/password-field";
import { Button, buttonVariants } from "@/components/ui/button";
import { Notice } from "@/components/ui/primitives";
import { api, loadPage, messageOf } from "@/lib/client";
import { cn } from "@/lib/utils";

function useRequest() {
  const [state, setState] = useState<"idle" | "pending" | "done">("idle");
  const [error, setError] = useState<string | null>(null);
  async function run(action: () => Promise<unknown>) {
    setState("pending");
    setError(null);
    try {
      await action();
      setState("done");
    } catch (reason) {
      setError(messageOf(reason));
      setState("idle");
    }
  }
  return { state, error, run };
}

/** The part of the link after "#". The browser never sends it to a server by itself. */
function linkToken(): string {
  const token = window.location.hash.slice(1);
  if (token.length < 20) {
    throw new Error("This link is not complete. Copy the whole link from the email.");
  }
  return token;
}

function Heading({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <>
      <h1 className="text-[34px] font-light leading-tight tracking-[-0.03em]">{title}</h1>
      <p className="mb-7 mt-1.5 leading-6 text-muted">{children}</p>
    </>
  );
}

const wide = cn(buttonVariants({ variant: "dark" }), "w-full");

export function ForgotForm() {
  const [email, setEmail] = useState("");
  const { state, error, run } = useRequest();
  if (state === "done") {
    return (
      <div role="status">
        <Heading title="Look in your email">
          If {email} has an account, a link is on its way. It works for one hour.
        </Heading>
        <Link href="/login" className={wide}>Back to sign in</Link>
      </div>
    );
  }
  return (
    <>
      <Heading title="Forgot your password?">
        Enter your email and we send you a link to choose a new one.
      </Heading>
      <form
        className="space-y-4"
        onSubmit={(event) => {
          event.preventDefault();
          void run(() => api("/auth/password/forgot", { method: "POST", auth: false, json: { email } }));
        }}
      >
        <div>
          <label htmlFor="email" className="label">Email</label>
          <input id="email" type="email" className="field" required autoComplete="email" value={email} onChange={(event) => setEmail(event.target.value)} />
        </div>
        {error ? <Notice>{error}</Notice> : null}
        <Button type="submit" className="w-full" disabled={state === "pending"}>
          {state === "pending" ? <Loader2 className="animate-spin" aria-hidden /> : null}
          Send the link
        </Button>
      </form>
      <p className="mt-6 text-center">
        <Link href="/login" className="font-medium underline underline-offset-4">Back to sign in</Link>
      </p>
    </>
  );
}

export function ResetForm({ minLength }: { minLength: number }) {
  const [password, setPassword] = useState("");
  const { state, error, run } = useRequest();
  if (state === "done") {
    return (
      <div role="status">
        <Heading title="Password changed">You were signed out everywhere. Sign in with the new one.</Heading>
        <Link href="/login" className={wide}>Sign in</Link>
      </div>
    );
  }
  return (
    <>
      <Heading title="Choose a new password">This signs you out on all your devices.</Heading>
      <form
        className="space-y-4"
        onSubmit={(event) => {
          event.preventDefault();
          void run(async () => {
            const token = linkToken();
            await api("/auth/password/reset", { method: "POST", auth: false, json: { token, password } });
          });
        }}
      >
        <PasswordField id="password" label="New password" value={password} onChange={setPassword} minLength={minLength} />
        {error ? <Notice>{error}</Notice> : null}
        <Button type="submit" className="w-full" disabled={state === "pending"}>
          {state === "pending" ? <Loader2 className="animate-spin" aria-hidden /> : null}
          Save password
        </Button>
      </form>
      <p className="mt-6 text-center">
        <Link href="/forgot" className="font-medium underline underline-offset-4">Send me a new link</Link>
      </p>
    </>
  );
}

/** Needs a click, because some mail programs open every link to check it. */
export function VerifyForm() {
  const { state, error, run } = useRequest();
  if (state === "done") {
    return (
      <div role="status">
        <Heading title="Email confirmed">Thank you. You can now reset your password by email.</Heading>
        {/* A fresh page, or the reminder to confirm would still show from the cache. */}
        <Button className="w-full" onClick={() => loadPage("/")}>Continue</Button>
      </div>
    );
  }
  return (
    <>
      <Heading title="Confirm your email">One click, and we know this address is yours.</Heading>
      <div className="space-y-4">
        {error ? <Notice>{error}</Notice> : null}
        <Button
          className="w-full"
          disabled={state === "pending"}
          onClick={() =>
            void run(async () => {
              const token = linkToken();
              await api("/auth/email/verify", { method: "POST", auth: false, json: { token } });
            })
          }
        >
          {state === "pending" ? <Loader2 className="animate-spin" aria-hidden /> : null}
          Confirm my email
        </Button>
      </div>
      <p className="mt-6 text-center">
        <Link href="/" className="font-medium underline underline-offset-4">Go to Securebox</Link>
      </p>
    </>
  );
}
