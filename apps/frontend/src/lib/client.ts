"use client";

const REFRESHED_AT = "securebox.refreshedAt";

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly code: string | null,
    readonly details: Record<string, unknown> | null,
  ) {
    super(message);
  }
}

function csrfToken(): string {
  const match = document.cookie.match(/(?:^|; )sb_csrf=([^;]*)/);
  return match?.[1] ?? "";
}

function send(path: string, init: RequestInit): Promise<Response> {
  const headers = new Headers(init.headers);
  headers.set("X-CSRF-Token", csrfToken());
  return fetch(`/api/securebox${path}`, { ...init, headers });
}

/** Load a page from the server, so nothing of the last session stays in memory. */
export function loadPage(address: string): void {
  window.location.assign(address);
}

export function markSessionFresh(): void {
  window.localStorage.setItem(REFRESHED_AT, String(Date.now()));
}

async function rotate(): Promise<boolean> {
  // Another tab may have refreshed while this one waited for the lock.
  // Refresh tokens are single use, so sending the same one twice would end
  // the session.
  const last = Number(window.localStorage.getItem(REFRESHED_AT) ?? 0);
  if (Date.now() - last < 5_000) return true;
  const response = await send("/auth/refresh", { method: "POST" });
  if (response.ok) markSessionFresh();
  return response.ok;
}

/** Renew the session. Tabs take turns. */
export async function refreshSession(): Promise<boolean> {
  try {
    if (!navigator.locks) return await rotate();
    return await navigator.locks.request("securebox-refresh", rotate);
  } catch {
    return false;
  }
}

async function toError(response: Response): Promise<ApiError> {
  const body = (await response.json().catch(() => null)) as {
    error?: { message?: string; code?: string; details?: unknown };
  } | null;
  const details = body?.error?.details;
  const first = Array.isArray(details) ? (details[0] as { msg?: string } | undefined) : undefined;
  return new ApiError(
    first?.msg ?? body?.error?.message ?? `The server answered with HTTP ${response.status}.`,
    response.status,
    body?.error?.code ?? null,
    details && !Array.isArray(details) ? (details as Record<string, unknown>) : null,
  );
}

export async function api<T>(
  path: string,
  options: { method?: string; json?: unknown; body?: Blob; auth?: boolean } = {},
): Promise<T> {
  const init: RequestInit = { method: options.method ?? "GET" };
  if (options.json !== undefined) {
    init.body = JSON.stringify(options.json);
    init.headers = { "Content-Type": "application/json" };
  } else if (options.body) {
    init.body = options.body;
    init.headers = { "Content-Type": "application/zip" };
  }
  let response: Response;
  try {
    response = await send(path, init);
    if (response.status === 401 && options.auth !== false) {
      const error = await toError(response.clone());
      if (error.code === "invalid_credentials") throw error;
      if (!(await refreshSession())) {
        const next = window.location.pathname + window.location.search;
        loadPage(`/login?next=${encodeURIComponent(next)}`);
        throw error;
      }
      response = await send(path, init);
    }
  } catch (error) {
    if (error instanceof ApiError) throw error;
    throw new ApiError("Could not reach the server. Check your connection.", 0, null, null);
  }
  if (!response.ok) throw await toError(response);
  return (response.status === 204 ? undefined : await response.json()) as T;
}

export function messageOf(error: unknown): string {
  return error instanceof Error ? error.message : "Something went wrong. Try again.";
}
