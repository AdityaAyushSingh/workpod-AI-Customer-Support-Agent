import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

/**
 * UX gate for /admin: redirect to /login when the client-side session flag is absent.
 * This is convenience only — the real authorization is the JWT the backend checks on
 * every /api/admin request (it returns 401 without a valid admin token).
 */
export function middleware(req: NextRequest) {
  const flag = req.cookies.get("rf_admin");
  if (!flag) {
    const url = req.nextUrl.clone();
    url.pathname = "/login";
    return NextResponse.redirect(url);
  }
  return NextResponse.next();
}

export const config = {
  matcher: ["/admin/:path*"],
};
