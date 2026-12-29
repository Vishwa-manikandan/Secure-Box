"use client";

import Link from "next/link";
import { useState } from "react";
import { Loader2 } from "lucide-react";

import { PasswordField } from "@/components/auth/password-field";
import { Button } from "@/components/ui/button";
import { Notice, SheetNotice } from "@/components/ui/primitives";
import { safeNext } from "@/lib/api";
import { api, markSessionFresh, messageOf } from "@/lib/client";

export function AuthForm({
  mode,
  next,
  minLength,
  canRegister,
  canReset = false,
  sheetNotice = false,
}: {
  mode: "login" | "register";
  next?: string;
  minLength: number;
  canRegister: boolean;
  canReset?: boolean;
  sheetNotice?: boolean;
}) {
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const register = mode === "register";
  const destination = safeNext(next);
  const suffix = destination === "/" ? "" : `?next=${encodeURIComponent(destination)}`;

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setPending(true);
    setError(null);
    try {
      await api(`/auth/${mode}`, {
        method: "POST",
        auth: false,
        json: register ? { display_name: name, email, password } : { email, password },
      });
      markSessionFresh();
      window.location.assign(destination);
    } catch (reason) {
      setError(messageOf(reason));
      setPending(false);
    }
  }

  return (
    <>
      <h1 className="text-[34px] font-light leading-tight tracking-[-0.03em]">
        {register ? "Create your account" : "Welcome back"}
      </h1>
      <p className="mb-7 mt-1.5 text-muted">
        {register ? "Your projects and scans stay private to you." : "Sign in to see your projects."}
      </p>
      <form onSubmit={submit} className="space-y-4">
        {register ? (
          <div>
            <label htmlFor="name" className="label">Name</label>
            <input id="name" className="field" required maxLength={120} autoComplete="name" value={name} onChange={(event) => setName(event.target.value)} />
          </div>
        ) : null}
        <div>
          <label htmlFor="email" className="label">Email</label>
          <input id="email" type="email" className="field" required autoComplete="email" value={email} onChange={(event) => setEmail(event.target.value)} />
        </div>
        <PasswordField
          id="password"
          label="Password"
          value={password}
          onChange={setPassword}
          minLength={register ? minLength : undefined}
          aside={
            canReset ? (
              <Link href="/forgot" className="text-[13px] text-muted underline underline-offset-4 hover:text-ink">
                Forgot password?
              </Link>
            ) : null
          }
        />
        {sheetNotice ? <SheetNotice /> : null}
        {error ? <Notice>{error}</Notice> : null}
        <Button type="submit" className="w-full" disabled={pending}>
          {pending ? <Loader2 className="animate-spin" aria-hidden /> : null}
          {register ? "Create account" : "Sign in"}
        </Button>
      </form>
      {register || canRegister ? (
        <p className="mt-6 text-center text-muted">
          {register ? "Already have an account?" : "New here?"}{" "}
          <Link href={`/${register ? "login" : "register"}${suffix}`} className="font-medium text-ink underline underline-offset-4">
            {register ? "Sign in" : "Create an account"}
          </Link>
        </p>
      ) : null}
    </>
  );
}
