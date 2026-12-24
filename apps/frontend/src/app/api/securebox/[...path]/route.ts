import type { NextRequest } from "next/server";

export const dynamic = "force-dynamic";
export const runtime = "nodejs";

const API_BASE = process.env.SECUREBOX_API_URL ?? "http://127.0.0.1:8000";
const FORWARDED = ["accept", "content-type", "origin", "sec-fetch-site", "x-csrf-token"];
const RETURNED = ["content-type", "content-disposition", "x-request-id"];

type RouteContext = { params: Promise<{ path: string[] }> };

/** Same-origin proxy, so session cookies never leave this site. */
async function proxy(request: NextRequest, context: RouteContext): Promise<Response> {
  const { path } = await context.params;
  if (path.some((part) => part === "." || part === "..")) {
    return Response.json({ error: { code: "not_found", message: "Not found." } }, { status: 404 });
  }
  const target = new URL(`/api/v1/${path.map(encodeURIComponent).join("/")}`, API_BASE);
  target.search = request.nextUrl.search;

  const headers = new Headers();
  for (const name of FORWARDED) {
    const value = request.headers.get(name);
    if (value) headers.set(name, value);
  }
  const cookies = request.cookies
    .getAll()
    .filter(({ name }) => name.startsWith("sb_"))
    .map(({ name, value }) => `${name}=${value}`);
  if (cookies.length > 0) headers.set("cookie", cookies.join("; "));

  const hasBody = request.method !== "GET" && request.method !== "HEAD" && request.body !== null;
  try {
    const upstream = await fetch(target, {
      method: request.method,
      headers,
      cache: "no-store",
      redirect: "manual",
      ...(hasBody ? { body: request.body, duplex: "half" } : {}),
    } as RequestInit);

    const responseHeaders = new Headers({ "cache-control": "no-store" });
    for (const name of RETURNED) {
      const value = upstream.headers.get(name);
      if (value) responseHeaders.set(name, value);
    }
    for (const cookie of upstream.headers.getSetCookie()) {
      responseHeaders.append("set-cookie", cookie);
    }
    return new Response(upstream.status === 204 ? null : upstream.body, {
      status: upstream.status,
      headers: responseHeaders,
    });
  } catch {
    return Response.json(
      { error: { code: "api_unreachable", message: "The Securebox server is not reachable." } },
      { status: 502 },
    );
  }
}

export {
  proxy as DELETE,
  proxy as GET,
  proxy as PATCH,
  proxy as POST,
  proxy as PUT,
};
