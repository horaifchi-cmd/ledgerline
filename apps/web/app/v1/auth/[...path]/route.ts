import { type NextRequest } from "next/server";

import { apiTimeout } from "@/lib/api-timeout.mjs";
import { clientIpHeaders } from "@/lib/client-ip.mjs";

export const dynamic = "force-dynamic";

const API_URL = process.env.API_URL ?? "http://127.0.0.1:8000";
const ROUTES: Record<string, "GET" | "POST"> = {
  "google/start": "GET",
  "google/callback": "GET",
  "sign-out": "POST",
};

/**
 * Forwards the sign-in routes to the API on this site's own origin, so the
 * cookies it sets belong here. Only the listed routes pass through.
 */
async function forward(request: NextRequest, context: { params: Promise<{ path: string[] }> }) {
  const path = (await context.params).path.join("/");
  if (ROUTES[path] !== request.method) return new Response("Not found", { status: 404 });

  const headers = new Headers(clientIpHeaders(request.headers.get("x-forwarded-for")));
  for (const name of ["cookie", "content-type", "origin", "accept"]) {
    const value = request.headers.get(name);
    if (value) headers.set(name, value);
  }

  let upstream: Response;
  try {
    upstream = await fetch(`${API_URL}/v1/auth/${path}${request.nextUrl.search}`, {
      method: request.method,
      headers,
      body: request.method === "POST" ? await request.text() : undefined,
      redirect: "manual",
      cache: "no-store",
      signal: AbortSignal.timeout(apiTimeout(20_000)),
    });
  } catch {
    return new Response(null, { status: 303, headers: { location: "/sign-in?error=unavailable" } });
  }

  const out = new Headers({ "cache-control": "no-store", "referrer-policy": "no-referrer" });
  for (const name of ["content-type", "location", "retry-after"]) {
    const value = upstream.headers.get(name);
    if (value) out.set(name, value);
  }
  for (const cookie of upstream.headers.getSetCookie()) out.append("set-cookie", cookie);
  return new Response(upstream.body, { status: upstream.status, headers: out });
}

export { forward as GET, forward as POST };
