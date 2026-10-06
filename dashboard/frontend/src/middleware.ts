import { NextResponse, type NextRequest } from "next/server";

/**
 * Sends an unauthenticated visitor to `/login` before a page renders.
 *
 * The session cookie is httpOnly, so this only checks that it is present; the backend validates the
 * signature on every call, and the API's 401 turns into a redirect too. The synthetic build has no
 * backend (no `NEXT_PUBLIC_API_BASE_URL`) and no login, so it is let through.
 */
const SESSION_COOKIE = "session";
const SYNTHETIC_BUILD = !process.env.NEXT_PUBLIC_API_BASE_URL;

export function middleware(request: NextRequest) {
  if (SYNTHETIC_BUILD) return NextResponse.next();

  const { pathname, search } = request.nextUrl;
  if (pathname === "/login" || pathname.startsWith("/login/")) return NextResponse.next();

  if (request.cookies.has(SESSION_COOKIE)) return NextResponse.next();

  const url = request.nextUrl.clone();
  url.pathname = "/login";
  url.search = "";
  url.searchParams.set("next", `${pathname}${search}`);
  return NextResponse.redirect(url);
}

export const config = {
  // Skip Next internals, the /api rewrite and static files; everything else needs a session.
  matcher: ["/((?!api|_next/static|_next/image|favicon.ico|icon.svg).*)"],
};
