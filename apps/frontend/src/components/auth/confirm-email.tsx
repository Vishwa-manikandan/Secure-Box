"use client";

import { useState } from "react";
import { MailCheck } from "lucide-react";

import { Button } from "@/components/ui/button";
import { api, messageOf } from "@/lib/client";

/** Shown until the person has opened the link in their email. */
export function ConfirmEmail({ email }: { email: string }) {
  const [state, setState] = useState<"idle" | "pending" | "sent">("idle");
  const [error, setError] = useState<string | null>(null);

  async function send() {
    setState("pending");
    setError(null);
    try {
      await api("/auth/email/send", { method: "POST" });
      setState("sent");
    } catch (reason) {
      setError(messageOf(reason));
      setState("idle");
    }
  }

  return (
    <section
      aria-label="Confirm your email"
      className="mb-4 flex flex-wrap items-center gap-x-4 gap-y-3 rounded-[20px] bg-amber-100 px-4 py-3 text-amber-950"
    >
      <MailCheck className="hidden h-5 w-5 shrink-0 sm:block" aria-hidden />
      <p role={error ? "alert" : "status"} className="min-w-0 flex-1 basis-56 leading-5 [overflow-wrap:anywhere]">
        {error ??
          (state === "sent"
            ? `We sent a new link to ${email}. It can take a minute. Look in spam too.`
            : `Open the link we sent to ${email}, so you can get back in if you forget your password.`)}
      </p>
      {state === "sent" ? null : (
        <Button variant="light" size="sm" disabled={state === "pending"} onClick={send}>
          Send it again
        </Button>
      )}
    </section>
  );
}
