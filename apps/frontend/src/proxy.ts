import { NextResponse, type NextRequest } from "next/server";

const PUBLIC = new Set(["/login", "/register", "/session", "/forgot", "/reset", "/verify"]);

/**
 * Send visitors without an access cookie to sign in. This only decides which
 * page to show; the API checks the session on every request.
 */
export function proxy(request: NextRequest) {
  const { pathname, search } = request.nextUrl;
  if (!PUBLIC.has(pathname) && !request.cookies.has("sb_access")) {
    const url = request.nextUrl.clone();
    // The CSRF cookie outlives the access cookie, so it hints at a session
    // that can be renewed without asking for the password.
    url.pathname = request.cookies.has("sb_csrf") ? "/session" : "/login";
    url.search = pathname === "/" ? "" : `?next=${encodeURIComponent(pathname + search)}`;
    return NextResponse.redirect(url);
  }
  const headers = new Headers(request.headers);
  headers.set("x-pathname", pathname + search);
  return NextResponse.next({ request: { headers } });
}

export const config = {
  matcher: ["/((?!api/|_next/|icon.svg|favicon.ico).*)"],
};
