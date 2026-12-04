import { NextResponse, type NextRequest } from "next/server";

import { isPublicPath } from "./lib/public-paths.mjs";

/**
 * Coarse route protection (Next 16 proxy). The session token is verified
 * properly in server code (lib/session.ts); this only checks for the cookie so
 * unauthenticated visitors land on /sign-in with the intended destination.
 */
export default function proxy(request: NextRequest) {
  const { pathname, search } = request.nextUrl;
  const hasSession = Boolean(request.cookies.get("mi_session")?.value);

  // A cookie can be present but tampered or expired. The sign-in page verifies
  // the token itself and redirects valid sessions onward, so never bounce here:
  // doing both would create a redirect loop.
  if (!hasSession && !isPublicPath(pathname)) {
    const url = new URL("/sign-in", request.url);
    url.searchParams.set("next", `${pathname}${search}`);
    return NextResponse.redirect(url);
  }

  return NextResponse.next();
}

export const config = {
  matcher: ["/((?!api|_next/static|_next/image|favicon.ico|icon.svg|robots.txt).*)"],
};
