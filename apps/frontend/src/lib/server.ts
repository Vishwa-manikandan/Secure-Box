import "server-only";

import { cookies, headers } from "next/headers";
import { redirect } from "next/navigation";

const API_BASE = process.env.SECUREBOX_API_URL ?? "http://127.0.0.1:8000";

export type ApiResult<T> =
  | { data: T; error: null; status: number }
  | { data: null; error: string; status: number };

/** Call the API as the signed-in user. An ended session goes to /session. */
export async function fetchApi<T>(path: string): Promise<ApiResult<T>> {
  const access = (await cookies()).get("sb_access")?.value;
  let response: Response;
  try {
    response = await fetch(`${API_BASE}/api/v1${path}`, {
      cache: "no-store",
      headers: {
        Accept: "application/json",
        ...(access ? { Cookie: `sb_access=${access}` } : {}),
      },
    });
  } catch {
    return { data: null, error: "Securebox cannot reach its server right now.", status: 0 };
  }
  if (response.status === 401) {
    const next = (await headers()).get("x-pathname") ?? "/";
    redirect(`/session?next=${encodeURIComponent(next)}`);
  }
  if (!response.ok) {
    const body = (await response.json().catch(() => null)) as {
      error?: { message?: string };
    } | null;
    return {
      data: null,
      error: body?.error?.message ?? `The server answered with HTTP ${response.status}.`,
      status: response.status,
    };
  }
  return { data: (await response.json()) as T, error: null, status: response.status };
}
